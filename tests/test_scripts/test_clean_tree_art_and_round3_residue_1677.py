"""#1677: the SHA-256 of an ART file that does not ship stays only where the registry records it.

ART's recommendations, training-fit metrics, artifact index and model are not in the release
(#1670). Two shipped inventories still carry their SHA-256 values and keep their bytes, because
shipped records pin them or shipped code checks one against the other. The builder reads the
identities from those inventories, searches every file it writes, and refuses a tree in which
another file carries one, or in which a recorded file carries a different number. The hashes
below are synthetic.

The last tests cover the statements that left the shipped documents: the outcome of the
Round-3 inclusion gate (#1672) and what ART recommended (#1679).
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

import pytest

from scripts.adhoc import build_public_clean_tree_20261116 as clean_tree
from tests.release_tree import declared_manifest

REPO_ROOT = Path(__file__).resolve().parents[2]
BASELINE = "frozen_baseline.json"
AVAILABILITY = "provenance/frozen_distribution/availability.json"
INDEX = "outputs/art/INDEX.md"
RECS, MODEL, TRAIN, INDEX_HASH, REDACTED, CV = ("a" * 64, "b" * 64, "c" * 64, "d" * 64, "e" * 64, "f" * 64)
RULE: dict = {
    "decision": "#1677",
    "reason": "inventories that shipped records pin",
    "identities": {
        "baseline": BASELINE,
        "baseline_entities": ["ent:art_index", "ent:art_model", "ent:art_recommendations", "ent:art_train"],
        "availability": AVAILABILITY,
        "availability_originals": [INDEX],
    },
    "files": [
        {"path": BASELINE, "hashes": 4, "reason": "two shipped records pin its SHA-256"},
        {"path": AVAILABILITY, "hashes": 2, "reason": "shipped code checks it against the baseline"},
    ],
}
FILES = {
    BASELINE: json.dumps({"entities": {
        "ent:art_cv": {"path": "outputs/art/cv.csv", "sha256": CV},
        "ent:art_index": {"path": INDEX, "sha256": INDEX_HASH},
        "ent:art_model": {"path": "outputs/art/model.pkl", "sha256": MODEL},
        "ent:art_recommendations": {"path": "outputs/art/recs.csv", "sha256": RECS},
        "ent:art_train": {"path": "outputs/art/train.csv", "sha256": TRAIN},
    }}),
    AVAILABILITY: json.dumps({"schema_version": 1, "files": {INDEX: {
        "sha256": INDEX_HASH, "status": "withheld",
        "derivative": {"path": "data/redacted/INDEX.redacted.md", "sha256": REDACTED},
    }}}),
    # The held-out score's file ships, so its hash is not searched for.
    "provenance/supplement/inputs.json": json.dumps({"cv_sha256": CV}),
}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        check=True, capture_output=True, text=True,
    ).stdout.strip()


def _repo(tmp_path: Path, files: dict[str, str], rule: dict | None = RULE,
          added: bytes | None = None, other: dict | None = None,
          more_rules: dict | None = None) -> tuple[Path, str, Path]:
    """A one-commit repository; ``added`` becomes a file added from outside Git."""
    data_root = tmp_path / "data-root"
    kept_in_scope = []
    if added is not None:
        (data_root / "outputs").mkdir(parents=True)
        (data_root / "outputs/added.txt").write_bytes(added)
        kept_in_scope = [{"path": "outputs/added.txt", "tracked_in_git": False, "hash_record": "added_record.json"}]
        files = {**files, "added_record.json": json.dumps({
            "path": "outputs/added.txt", "sha256": hashlib.sha256(added).hexdigest(), "size_bytes": len(added),
        })}
    registry = {
        "follow_up_paper": {"tracked_paths": [{"path": "scripts/followup.py", "kind": "file"}]},
        "clean_tree": {
            **({"art_identities_kept": rule} if rule else {}),
            **({"art_other_identities": other} if other else {}),
            **(more_rules or {}),
        },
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


def _changed(**changes: object) -> dict:
    rule = copy.deepcopy(RULE)
    for key, value in changes.items():
        target = rule
        *parents, leaf = key.split("__")
        for parent in parents:
            target = target[int(parent) if parent.isdigit() else parent]
        if value is None:
            del target[int(leaf) if leaf.isdigit() else leaf]
        else:
            target[int(leaf) if leaf.isdigit() else leaf] = value
    return rule


def test_recorded_files_keep_their_identities(tmp_path: Path) -> None:
    repo, commit, data_root = _repo(tmp_path, FILES)
    out = tmp_path / "tree"
    manifest = clean_tree.build(repo, commit, out, data_root, None)

    for name, text in FILES.items():
        assert (out / name).read_text(encoding="utf-8") == text, name
    assert manifest["art_identities_kept"] == {
        "decision": "#1677",
        "reason": RULE["reason"],
        "identity_count": 5,
        "files": [{"path": BASELINE, "hashes": 4}, {"path": AVAILABILITY, "hashes": 2}],
    }
    # The manifest names the files and the counts, not the hashes.
    text = json.dumps(manifest["art_identities_kept"])
    assert not any(value in text for value in (RECS, MODEL, TRAIN, INDEX_HASH, REDACTED))
    assert clean_tree.verify(out)["clear"] is True


@pytest.mark.parametrize("identity", [RECS, MODEL, TRAIN, INDEX_HASH, REDACTED])
def test_an_identity_in_an_unrecorded_file_is_refused(tmp_path: Path, identity: str) -> None:
    files = {**FILES, "provenance/deposit/old_build_record.json": json.dumps({"added": [{"sha256": identity}]})}
    repo, commit, data_root = _repo(tmp_path, files)
    with pytest.raises(ValueError, match=r"old_build_record\.json") as error:
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert identity not in str(error.value), "the refusal must not repeat the hash"
    assert not (tmp_path / "tree").exists()


def test_an_added_file_carrying_an_identity_is_refused(tmp_path: Path) -> None:
    repo, commit, data_root = _repo(tmp_path, FILES, added=f"sha256 {RECS}\n".encode())
    with pytest.raises(ValueError, match=r"outputs/added\.txt"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


@pytest.mark.parametrize("rule, message", [
    (_changed(files__0__hashes=3), "frozen_baseline.json"),
    (_changed(files__1__hashes=1), "availability.json"),
    (_changed(files__1=None), "availability.json"),
])
def test_a_recorded_count_must_be_the_count_found(tmp_path: Path, rule: dict, message: str) -> None:
    repo, commit, data_root = _repo(tmp_path, FILES, rule=rule)
    with pytest.raises(ValueError, match=message):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


def test_a_recorded_file_without_an_identity_is_refused(tmp_path: Path) -> None:
    rule = _changed()
    rule["files"].append({"path": "provenance/supplement/inputs.json", "hashes": 1, "reason": "stale entry"})
    repo, commit, data_root = _repo(tmp_path, FILES, rule=rule)
    with pytest.raises(ValueError, match=r"supplement/inputs\.json"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


@pytest.mark.parametrize("rule, message", [
    (_changed(decision="owner"), "decision"),
    (_changed(reason=" "), "reason"),
    (_changed(files=[]), "files"),
    (_changed(files__0__reason=""), "reason"),
    (_changed(files__0__hashes=0), "hashes"),
    (_changed(files__0__path="absent.json"), "absent"),
    (_changed(identities__baseline="absent.json"), "absent"),
    (_changed(identities__baseline_entities=[], identities__availability_originals=[]), "identities"),
])
def test_a_stale_or_unexplained_rule_is_refused(rule: dict, message: str) -> None:
    registry = {"follow_up_paper": {"tracked_paths": []}, "clean_tree": {"art_identities_kept": rule},
                "kept_in_scope": []}
    entries = [("100644", "0" * 40, path) for path in ("LICENSE", BASELINE, AVAILABILITY)]
    with pytest.raises(ValueError, match=message):
        clean_tree.plan(entries, registry)


@pytest.mark.parametrize("rule, message", [
    (_changed(identities__baseline_entities=[*RULE["identities"]["baseline_entities"], "ent:gone"]), "ent:gone"),
    (_changed(identities__availability_originals=["outputs/art/gone.md"]), "gone.md"),
])
def test_an_identity_source_that_names_nothing_is_refused(tmp_path: Path, rule: dict, message: str) -> None:
    repo, commit, data_root = _repo(tmp_path, FILES, rule=rule)
    with pytest.raises(ValueError, match=message):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


def _baseline_with(recs_hash: str) -> str:
    baseline = json.loads(FILES[BASELINE])
    baseline["entities"]["ent:art_recommendations"]["sha256"] = recs_hash
    return json.dumps(baseline)


def test_a_non_shipping_file_that_ships_under_another_path_is_refused(tmp_path: Path) -> None:
    """#1758: the manifest would publish its SHA-256, so the file's own digest is checked."""
    copy_text = "rec_id,value\nA,1\n"
    digest = hashlib.sha256(copy_text.encode()).hexdigest()
    files = {**FILES, BASELINE: _baseline_with(digest), "notes/copy_of_recs.csv": copy_text}
    repo, commit, data_root = _repo(tmp_path, files)
    with pytest.raises(ValueError, match=r"notes/copy_of_recs\.csv") as error:
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert digest not in str(error.value)


def test_an_added_file_that_is_a_non_shipping_file_is_refused(tmp_path: Path) -> None:
    added = b"rec_id,value\nA,1\n"
    files = {**FILES, BASELINE: _baseline_with(hashlib.sha256(added).hexdigest())}
    repo, commit, data_root = _repo(tmp_path, files, added=added)
    with pytest.raises(ValueError, match=r"outputs/added\.txt"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


def test_an_identity_in_upper_case_is_found(tmp_path: Path) -> None:
    files = {**FILES, "provenance/old_record.json": json.dumps({"sha256": RECS.upper()})}
    repo, commit, data_root = _repo(tmp_path, files)
    with pytest.raises(ValueError, match=r"old_record\.json"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


def test_an_identity_in_a_file_name_is_refused(tmp_path: Path) -> None:
    files = {**FILES, f"provenance/blobs/{MODEL}.txt": "a blob named by its hash\n"}
    repo, commit, data_root = _repo(tmp_path, files)
    with pytest.raises(ValueError, match="file name") as error:
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert MODEL not in str(error.value)


def test_an_identity_in_a_symlink_target_is_refused(tmp_path: Path) -> None:
    repo, _, data_root = _repo(tmp_path, FILES)
    os.symlink(f"blobs/{TRAIN}", repo / "latest")
    _git(repo, "add", "--all")
    _git(repo, "commit", "-q", "-m", "a link")
    with pytest.raises(ValueError, match="symlink target"):
        clean_tree.build(repo, _git(repo, "rev-parse", "HEAD"), tmp_path / "tree", data_root, None)


def test_an_identity_in_the_replacement_licence_is_refused(tmp_path: Path) -> None:
    repo, commit, data_root = _repo(tmp_path, FILES)
    licence = tmp_path / "LICENSE.signed"
    licence.write_text(f"licence text\n{RECS}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="LICENSE"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, licence)


def test_an_identity_that_only_the_manifest_would_carry_is_refused(tmp_path: Path) -> None:
    """#1758: a line-filtered file's source digest goes into the manifest, not into a file."""
    listing = "# header\nscripts/followup.py\nscripts/keep.py\n"
    files = {**FILES, BASELINE: _baseline_with(hashlib.sha256(listing.encode()).hexdigest()),
             "config/list.txt": listing, "scripts/keep.py": "print('kept')\n"}
    repo, _, data_root = _repo(tmp_path, files)
    registry = json.loads((repo / clean_tree.REGISTRY).read_text(encoding="utf-8"))
    registry["clean_tree"]["line_filters"] = [{"path": "config/list.txt"}]
    (repo / clean_tree.REGISTRY).write_text(json.dumps(registry), encoding="utf-8")
    _git(repo, "add", "--all")
    _git(repo, "commit", "-q", "-m", "filter the list")
    with pytest.raises(ValueError, match="RELEASE_MANIFEST"):
        clean_tree.build(repo, _git(repo, "rev-parse", "HEAD"), tmp_path / "tree", data_root, None)
    assert not (tmp_path / "tree").exists()


# --- #1759: members of a distribution manifest, and the archives that hold the files --------

DISTRIBUTION = "provenance/frozen_distribution/manifest.json"
VIEWS = "provenance/frozen_distribution/redacted_manifest.json"
ARCHIVE, VIEWS_ARCHIVE = "9" * 64, "8" * 64
DISTRIBUTION_TEXT = json.dumps({
    "schema_version": 1,
    "archive": {"local_name": "bundle.tar.gz", "sha256": ARCHIVE, "size_bytes": 4096},
    "members": [
        {"entity_id": "ent:art_cv", "size_bytes": 10},
        {"entity_id": "ent:art_model", "size_bytes": 20},
        {"entity_id": "ent:art_recommendations", "size_bytes": 30},
        {"entity_id": "ent:art_train", "size_bytes": 40},
        {"entity_id": "ent:other", "size_bytes": 50},
    ],
}, indent=2) + "\n"
FILES_1759 = {
    **FILES,
    DISTRIBUTION: DISTRIBUTION_TEXT,
    VIEWS: json.dumps({"archive": {"sha256": VIEWS_ARCHIVE, "size_bytes": 7}, "members": []}, indent=2) + "\n",
    "download.yaml": f"# Archive SHA256: {ARCHIVE}\n# Views SHA256: {VIEWS_ARCHIVE}\n",
}
OTHER: dict = {
    "issue": "#1759",
    "reason": "other identities of the files that do not ship",
    "stripped_members": {
        "path": DISTRIBUTION, "list_key": "members", "id_key": "entity_id", "removed": 3,
        "reason": "byte sizes of files that do not ship",
    },
    "containers": {
        "sources": [DISTRIBUTION, VIEWS],
        "reason": "hashes of archives that hold the files",
        "files": [{"path": DISTRIBUTION, "hashes": 1}, {"path": VIEWS, "hashes": 1}, {"path": "download.yaml", "hashes": 2}],
    },
}


def test_members_of_files_that_do_not_ship_leave_the_distribution_manifest(tmp_path: Path) -> None:
    repo, commit, data_root = _repo(tmp_path, FILES_1759, other=OTHER)
    out = tmp_path / "tree"
    manifest = clean_tree.build(repo, commit, out, data_root, None)

    shipped = json.loads((out / DISTRIBUTION).read_text(encoding="utf-8"))
    # The index entity is named by the rule but is not a member; the held-out score's file stays.
    assert [member["entity_id"] for member in shipped["members"]] == ["ent:art_cv", "ent:other"]
    assert shipped["archive"]["sha256"] == ARCHIVE
    assert (out / DISTRIBUTION).read_text(encoding="utf-8") == json.dumps(shipped, indent=2) + "\n"
    block = manifest["art_other_identities"]
    assert block == {
        "issue": "#1759",
        "reason": OTHER["reason"],
        "stripped_members": {"path": DISTRIBUTION, "removed": 3},
        "containers": {"count": 2, "files": OTHER["containers"]["files"]},
    }
    assert "stripped_members" not in manifest["art_identities_kept"]
    # The unstripped manifest's digest commits to the removed entries, so the tree does not record it (#1766).
    text = (out / clean_tree.MANIFEST).read_text(encoding="utf-8")
    assert hashlib.sha256(DISTRIBUTION_TEXT.encode()).hexdigest() not in text
    assert ARCHIVE not in text and VIEWS_ARCHIVE not in text
    assert clean_tree.verify(out)["clear"] is True
    assert (repo / DISTRIBUTION).read_text(encoding="utf-8") == DISTRIBUTION_TEXT


def test_entries_that_stay_are_copied_to_the_tree_manifest(tmp_path: Path) -> None:
    """#1769: ``also_named`` records what stays and why; the tree manifest repeats it."""
    named = [{"path": VIEWS, "what": "one entry, by path and size", "reason": "tied to another file"}]
    repo, commit, data_root = _repo(tmp_path, FILES_1759, other={**OTHER, "also_named": named})
    manifest = clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert manifest["art_other_identities"]["also_named"] == named


# --- #1759, owner ruling of 2026-11-23: the redacted index's entries leave too ---------------

REDACTED_VIEW = "data/redacted/INDEX.redacted.md"
VIEWS_TEXT = json.dumps({
    "archive": {"sha256": VIEWS_ARCHIVE, "size_bytes": 7},
    "members": [{"path": REDACTED_VIEW, "size_bytes": 5}, {"path": "data/redacted/other.redacted.xlsx", "size_bytes": 6}],
}, indent=2) + "\n"
AVAILABILITY_TEXT = json.dumps({"schema_version": 1, "files": {
    INDEX: {"sha256": INDEX_HASH, "status": "withheld", "derivative": {"path": REDACTED_VIEW, "sha256": REDACTED}},
    "data/other.xlsx": {"sha256": "7" * 64, "status": "withheld",
                        "derivative": {"path": "data/redacted/other.redacted.xlsx", "sha256": "6" * 64}},
}}, indent=2) + "\n"
FILES_ENTRIES = {**FILES_1759, VIEWS: VIEWS_TEXT, AVAILABILITY: AVAILABILITY_TEXT}
#: With the availability entry gone, only the baseline still carries a value.
RULE_ENTRIES: dict = {**RULE, "files": [RULE["files"][0]]}
OTHER_ENTRIES: dict = {
    **OTHER,
    "stripped_entries": [
        {"path": VIEWS, "container": "members", "id_key": "path", "identifiers": [REDACTED_VIEW], "removed": 1,
         "decision": "#1759", "decided": "2026-11-23", "reason": "the redacted index is not in the release"},
        {"path": AVAILABILITY, "container": "files", "identifiers": [INDEX], "removed": 1,
         "reason": "its entry pins the redacted index"},
    ],
}


def test_the_redacted_index_leaves_both_inventories(tmp_path: Path) -> None:
    repo, commit, data_root = _repo(tmp_path, FILES_ENTRIES, rule=RULE_ENTRIES, other=OTHER_ENTRIES)
    out = tmp_path / "tree"
    manifest = clean_tree.build(repo, commit, out, data_root, None)

    views = json.loads((out / VIEWS).read_text(encoding="utf-8"))
    assert [member["path"] for member in views["members"]] == ["data/redacted/other.redacted.xlsx"]
    policy = json.loads((out / AVAILABILITY).read_text(encoding="utf-8"))
    assert list(policy["files"]) == ["data/other.xlsx"]
    # The block cites an issue; the one entry the owner ruled on carries the decision (#1773).
    assert manifest["art_other_identities"]["issue"] == "#1759" and "decision" not in manifest["art_other_identities"]
    assert manifest["art_other_identities"]["stripped_entries"] == [
        {"path": VIEWS, "removed": 1, "decision": "#1759", "decided": "2026-11-23"},
        {"path": AVAILABILITY, "removed": 1},
    ]
    # The values are read from the source commit, so the check still knows the redacted copy's hash.
    assert manifest["art_identities_kept"]["identity_count"] == 5
    assert manifest["art_identities_kept"]["files"] == [{"path": BASELINE, "hashes": 4}]
    text = (out / clean_tree.MANIFEST).read_text(encoding="utf-8")
    assert REDACTED not in text and hashlib.sha256(AVAILABILITY_TEXT.encode()).hexdigest() not in text
    assert REDACTED not in (out / AVAILABILITY).read_text(encoding="utf-8")
    assert clean_tree.verify(out)["clear"] is True
    assert (repo / AVAILABILITY).read_text(encoding="utf-8") == AVAILABILITY_TEXT


def test_the_removed_hash_is_still_searched_for(tmp_path: Path) -> None:
    files = {**FILES_ENTRIES, "docs/old_note.md": f"redacted copy: {REDACTED}\n"}
    repo, commit, data_root = _repo(tmp_path, files, rule=RULE_ENTRIES, other=OTHER_ENTRIES)
    with pytest.raises(ValueError, match=r"docs/old_note\.md") as error:
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    # The note is the only file out of place: the policy no longer carries a value (#1775).
    assert "availability.json" not in str(error.value)


def test_an_availability_entry_left_in_place_is_refused(tmp_path: Path) -> None:
    """Without the second rule the public policy still carries two values, which the hash rule no longer lists."""
    other = {**OTHER_ENTRIES, "stripped_entries": OTHER_ENTRIES["stripped_entries"][:1]}
    repo, commit, data_root = _repo(tmp_path, FILES_ENTRIES, rule=RULE_ENTRIES, other=other)
    with pytest.raises(ValueError, match=r"availability\.json"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


@pytest.mark.parametrize("change, message", [
    ({"removed": 2}, "removed 1"),
    ({"identifiers": []}, "identifiers"),
    ({"reason": ""}, "reason"),
    ({"container": "absent"}, "absent"),
    ({"path": "absent.json"}, "absent"),
])
def test_a_stale_or_unexplained_entry_rule_is_refused(tmp_path: Path, change: dict, message: str) -> None:
    entries = [{**OTHER_ENTRIES["stripped_entries"][0], **change}, OTHER_ENTRIES["stripped_entries"][1]]
    repo, commit, data_root = _repo(tmp_path, FILES_ENTRIES, rule=RULE_ENTRIES, other={**OTHER_ENTRIES, "stripped_entries": entries})
    with pytest.raises(ValueError, match=message):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


def test_an_identifier_that_matches_nothing_is_refused(tmp_path: Path) -> None:
    """#1773: the count alone does not show that each named entry was there."""
    first = {**OTHER_ENTRIES["stripped_entries"][0], "identifiers": [REDACTED_VIEW, "data/redacted/gone.md"]}
    other = {**OTHER_ENTRIES, "stripped_entries": [first, OTHER_ENTRIES["stripped_entries"][1]]}
    repo, commit, data_root = _repo(tmp_path, FILES_ENTRIES, rule=RULE_ENTRIES, other=other)
    with pytest.raises(ValueError, match="match no entry"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


@pytest.mark.parametrize("change, message", [
    # #1775: a date of decision needs the decision, and has to be a date.
    ({"decision": "owner"}, "decision"),
    ({"decided": "2026-11-23"}, "decided"),
    ({"decision": "#1759", "decided": "last week"}, "decided"),
    # A mapping has keys, not an id_key; a list entry has to be an object.
    ({"container": "archive", "id_key": "sha256"}, "id_key"),
])
def test_a_malformed_entry_rule_is_refused(tmp_path: Path, change: dict, message: str) -> None:
    base = {key: value for key, value in OTHER_ENTRIES["stripped_entries"][1].items()}
    first = OTHER_ENTRIES["stripped_entries"][0]
    if "container" in change:
        rule = {**first, **change, "identifiers": ["sha256"]}
        entries = [rule, base]
    else:
        entries = [first, {**base, **change}]
    repo, commit, data_root = _repo(tmp_path, FILES_ENTRIES, rule=RULE_ENTRIES, other={**OTHER_ENTRIES, "stripped_entries": entries})
    with pytest.raises(ValueError, match=message):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


def test_a_list_of_values_cannot_be_stripped_by_key() -> None:
    content = (json.dumps({"members": ["a", "b"]}, indent=2) + "\n").encode()
    rule = {"path": "list.json", "container": "members", "id_key": "path", "identifiers": ["a"]}
    with pytest.raises(ValueError, match="objects"):
        clean_tree.strip_entries(content, rule)


def test_a_file_named_by_two_stripping_rules_is_refused() -> None:
    twice = [OTHER_ENTRIES["stripped_entries"][0], {**OTHER_ENTRIES["stripped_entries"][0], "identifiers": ["x"]}]
    registry = {"follow_up_paper": {"tracked_paths": []},
                "clean_tree": {"art_identities_kept": RULE_ENTRIES,
                               "art_other_identities": {**OTHER_ENTRIES, "stripped_entries": twice}},
                "kept_in_scope": []}
    entries = [("100644", "0" * 40, path) for path in ("LICENSE", BASELINE, AVAILABILITY, DISTRIBUTION, VIEWS, "download.yaml")]
    with pytest.raises(ValueError, match="two stripping rules"):
        clean_tree.plan(entries, registry)


def test_the_tree_manifest_may_not_record_a_stripped_inventorys_digest(tmp_path: Path) -> None:
    """#1773: a masked file's source digest goes into the manifest; for a stripped inventory it must not."""
    masking = {"home_path_masking": {"decision": "#1732", "reason": "a user name in a path", "files": [AVAILABILITY]}}
    policy = json.loads(AVAILABILITY_TEXT)
    policy["files"]["data/other.xlsx"]["note"] = "copied from /Users/alice/data"
    files = {**FILES_ENTRIES, AVAILABILITY: json.dumps(policy, indent=2) + "\n"}
    repo, commit, data_root = _repo(tmp_path, files, rule=RULE_ENTRIES, other=OTHER_ENTRIES, more_rules=masking)
    with pytest.raises(ValueError, match="RELEASE_MANIFEST"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert not (tmp_path / "tree").exists()


def test_a_file_that_pins_a_stripped_inventory_is_refused(tmp_path: Path) -> None:
    digest = hashlib.sha256(AVAILABILITY_TEXT.encode()).hexdigest()
    files = {**FILES_ENTRIES, "provenance/candidate.json": json.dumps({"sha256": digest})}
    repo, commit, data_root = _repo(tmp_path, files, rule=RULE_ENTRIES, other=OTHER_ENTRIES)
    with pytest.raises(ValueError, match=r"provenance/candidate\.json"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


def test_a_wrong_count_of_stripped_members_is_refused(tmp_path: Path) -> None:
    other = copy.deepcopy(OTHER)
    other["stripped_members"]["removed"] = 4
    repo, commit, data_root = _repo(tmp_path, FILES_1759, other=other)
    with pytest.raises(ValueError, match="removed 3"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


def test_a_distribution_manifest_in_another_layout_is_refused(tmp_path: Path) -> None:
    """The rewrite must change the members only, so the source has to be in the form it writes."""
    files = {**FILES_1759, DISTRIBUTION: json.dumps(json.loads(DISTRIBUTION_TEXT))}
    repo, commit, data_root = _repo(tmp_path, files, other=OTHER)
    with pytest.raises(ValueError, match="layout"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


def test_a_file_that_pins_the_stripped_manifest_is_refused(tmp_path: Path) -> None:
    digest = hashlib.sha256(DISTRIBUTION_TEXT.encode()).hexdigest()
    files = {**FILES_1759, "provenance/candidate.json": json.dumps({"sha256": digest})}
    repo, commit, data_root = _repo(tmp_path, files, other=OTHER)
    with pytest.raises(ValueError, match=r"provenance/candidate\.json"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


def test_an_archive_hash_in_an_unrecorded_file_is_refused(tmp_path: Path) -> None:
    files = {**FILES_1759, "docs/notes.md": f"the bundle is {ARCHIVE}\n"}
    repo, commit, data_root = _repo(tmp_path, files, other=OTHER)
    with pytest.raises(ValueError, match=r"docs/notes\.md") as error:
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert ARCHIVE not in str(error.value)


def test_a_shipped_archive_is_refused(tmp_path: Path) -> None:
    bundle = "the archive itself\n"
    text = DISTRIBUTION_TEXT.replace(ARCHIVE, hashlib.sha256(bundle.encode()).hexdigest())
    files = {**FILES_1759, DISTRIBUTION: text, "download.yaml": f"# Views SHA256: {VIEWS_ARCHIVE}\n",
             "bundle/archive.bin": bundle}
    other = copy.deepcopy(OTHER)
    other["containers"]["files"][2]["hashes"] = 1
    repo, commit, data_root = _repo(tmp_path, files, other=other)
    with pytest.raises(ValueError, match=r"bundle/archive\.bin \(the file is an archive"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


def test_a_pin_of_the_stripped_manifest_in_upper_case_is_refused(tmp_path: Path) -> None:
    digest = hashlib.sha256(DISTRIBUTION_TEXT.encode()).hexdigest().upper()
    files = {**FILES_1759, "provenance/candidate.json": json.dumps({"sha256": digest})}
    repo, commit, data_root = _repo(tmp_path, files, other=OTHER)
    with pytest.raises(ValueError, match=r"provenance/candidate\.json"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


@pytest.mark.parametrize("change, message", [
    ({"issue": "owner"}, "issue"),
    ({"reason": ""}, "reason"),
    ({"also_named": [{"path": "absent.json", "what": "an entry", "reason": "tied to another file"}]}, "absent"),
    ({"also_named": [{"path": VIEWS, "what": "an entry"}]}, "also_named"),
    ({"stripped_members": {**OTHER["stripped_members"], "reason": ""}}, "reason"),
    ({"stripped_members": {**OTHER["stripped_members"], "removed": 0}}, "removed"),
    ({"stripped_members": {**OTHER["stripped_members"], "path": "absent.json"}}, "absent"),
    ({"containers": {**OTHER["containers"], "sources": []}}, "sources"),
    ({"containers": {**OTHER["containers"], "reason": " "}}, "reason"),
    ({"containers": {**OTHER["containers"], "files": [{"path": "download.yaml"}]}}, "hashes"),
])
def test_a_stale_or_unexplained_1759_rule_is_refused(change: dict, message: str) -> None:
    registry = {"follow_up_paper": {"tracked_paths": []},
                "clean_tree": {"art_identities_kept": RULE, "art_other_identities": {**OTHER, **change}},
                "kept_in_scope": []}
    entries = [("100644", "0" * 40, path) for path in ("LICENSE", BASELINE, AVAILABILITY, DISTRIBUTION, VIEWS, "download.yaml")]
    with pytest.raises(ValueError, match=message):
        clean_tree.plan(entries, registry)


@pytest.mark.parametrize("key", ["stripped_members", "stripped_entries", "containers", "also_named"])
def test_the_other_identities_under_the_hash_rule_are_refused(key: str) -> None:
    """#1767: in that earlier layout the builder accepted the registry and applied nothing."""
    rule = {**RULE, key: OTHER.get(key, [])}
    registry = {"follow_up_paper": {"tracked_paths": []}, "clean_tree": {"art_identities_kept": rule},
                "kept_in_scope": []}
    entries = [("100644", "0" * 40, path) for path in ("LICENSE", BASELINE, AVAILABILITY, DISTRIBUTION, VIEWS, "download.yaml")]
    with pytest.raises(ValueError, match="art_other_identities"):
        clean_tree.plan(entries, registry)


@pytest.mark.parametrize("clean, message", [
    # Stripping takes the entity names from the hash rule, so it cannot stand alone.
    ({"art_other_identities": OTHER}, "needs art_identities_kept"),
    ({"art_identities_kept": RULE, "art_other_identities": {"issue": "#1759", "reason": "nothing named"}},
     "names nothing"),
    ({"art_identities_kept": RULE,
      "art_other_identities": {**OTHER, "containers": {**OTHER["containers"], "files": "download.yaml"}}}, "files"),
])
def test_an_incomplete_other_identities_rule_is_refused(clean: dict, message: str) -> None:
    registry = {"follow_up_paper": {"tracked_paths": []}, "clean_tree": clean, "kept_in_scope": []}
    entries = [("100644", "0" * 40, path) for path in ("LICENSE", BASELINE, AVAILABILITY, DISTRIBUTION, VIEWS, "download.yaml")]
    with pytest.raises(ValueError, match=message):
        clean_tree.plan(entries, registry)


def test_a_symlink_named_as_a_recorded_file_is_refused() -> None:
    registry = {"follow_up_paper": {"tracked_paths": []}, "clean_tree": {"art_identities_kept": RULE},
                "kept_in_scope": []}
    entries = [("100644", "0" * 40, "LICENSE"), ("100644", "0" * 40, BASELINE),
               (clean_tree.SYMLINK_MODE, "0" * 40, AVAILABILITY)]
    with pytest.raises(ValueError, match="symlink"):
        clean_tree.plan(entries, registry)


def _clean_tree_manifest() -> dict | None:
    """The manifest of a public clean tree, or None, through the parser the other tests share (#1767)."""
    return declared_manifest(REPO_ROOT)


def _shipped_files() -> tuple[dict, list[str]]:
    """The registry and the regular files of the public tree, here or in a clean tree itself."""
    registry = json.loads((REPO_ROOT / clean_tree.REGISTRY).read_text(encoding="utf-8"))
    declared = _clean_tree_manifest()
    if declared is not None:
        return registry, [item["path"] for item in declared["files"] if "sha256" in item]
    tracked = subprocess.run(["git", "-C", str(REPO_ROOT), "ls-files", "-s", "-z"], capture_output=True, check=False)
    if tracked.returncode != 0 or not tracked.stdout:
        pytest.skip("not a Git checkout")
    entries = []
    for record in tracked.stdout.decode().split("\0"):
        if record:
            meta, path = record.split("\t", 1)
            entries.append((meta.split()[0], "0" * 40, path))
    chosen = clean_tree.plan(entries, registry)
    return registry, [path for mode, _, path in chosen["kept"] if mode != clean_tree.SYMLINK_MODE]


def _shipped_reader(registry: dict):
    """Read a kept file as the public tree ships it: here the stripping rules are applied in memory."""
    other = registry["clean_tree"].get("art_other_identities") or {}
    named = set(registry["clean_tree"]["art_identities_kept"]["identities"]["baseline_entities"])
    entry_rules = {rule["path"]: rule for rule in other.get("stripped_entries") or []}
    member_rule = other.get("stripped_members") or {}
    in_clean_tree = _clean_tree_manifest() is not None

    def read(path: str) -> bytes:
        data = (REPO_ROOT / path).read_bytes()
        if in_clean_tree:
            return data
        if path in entry_rules:
            return clean_tree.strip_entries(data, entry_rules[path])[0]
        if path == member_rule.get("path"):
            return clean_tree.strip_members(data, member_rule, named)[0]
        return data

    return read


def test_tracked_registry_confines_the_art_identities() -> None:
    """In this checkout, and in the public tree itself, the hashes sit only where recorded."""
    registry, paths = _shipped_files()
    rule = registry["clean_tree"].get("art_identities_kept")
    assert rule is not None, "without the rule the builder runs no check (#1758)"
    assert rule["decision"] == "#1677"
    read = _shipped_reader(registry)

    if _clean_tree_manifest() is None:
        # The source files give all six values, the redacted copy's among them. The sixth is the
        # earlier ART run's cross-validated metrics, out of the release since #1805.
        identities = clean_tree.kept_identities(rule, lambda path: (REPO_ROOT / path).read_bytes())
        assert len(identities) == 6
    else:
        # The public policy no longer has the entry that gave the fifth (#1759); the builder checked
        # it at build time against the source commit.
        baseline_only = {**rule, "identities": {**rule["identities"], "availability_originals": []}}
        identities = clean_tree.kept_identities(baseline_only, read)
        assert len(identities) == 5
    found = clean_tree.identity_hits(read, paths, identities)
    assert found == {entry["path"]: entry["hashes"] for entry in rule["files"]}
    assert found == {BASELINE: 5}
    # No shipped file is one of those files, is named by one of the values, or links to one (#1758).
    items = [{"path": path, "sha256": hashlib.sha256(read(path)).hexdigest()} for path in paths]
    assert clean_tree.identity_carriers(items, identities) == []
    if _clean_tree_manifest() is not None:
        assert clean_tree.identity_hits(read, [clean_tree.MANIFEST], identities) == {}


def test_tracked_registry_strips_the_art_entries_and_confines_the_archive_hashes() -> None:
    """#1759: three inventories ship without the entries of files that are not in the release."""
    registry, paths = _shipped_files()
    rule = registry["clean_tree"]["art_identities_kept"]
    other = registry["clean_tree"]["art_other_identities"]
    assert other["issue"] == "#1759" and "decision" not in other, "the owner ruled on one entry, not on the block"
    stripping, containers = other["stripped_members"], other["containers"]
    assert stripping["path"] == "provenance/frozen_distribution/manifest.json" and stripping["removed"] == 4
    in_clean_tree = _clean_tree_manifest() is not None

    def source(path: str) -> bytes:
        return (REPO_ROOT / path).read_bytes()

    members = [member["entity_id"] for member in json.loads(source(stripping["path"]))["members"]]
    named = set(rule["identities"]["baseline_entities"])
    if in_clean_tree:
        assert len(members) == 16 and not named & set(members)
    else:
        # Since #1805 the earlier run's cross-validated metrics are the fourth entry that goes.
        assert len(members) == 20 and len(named & set(members)) == 4
        assert clean_tree.strip_members(source(stripping["path"]), stripping, named)[1] == 4

    views_rule, policy_rule = other["stripped_entries"]
    assert views_rule["path"] == VIEWS and policy_rule["path"] == AVAILABILITY
    # The owner ruled on the entry of the views manifest; the policy's entry follows from the code.
    assert views_rule["decision"] == "#1759" and views_rule["decided"] == "2026-11-23"
    assert "decision" not in policy_rule
    views = [member["path"] for member in json.loads(source(VIEWS))["members"]]
    policy = list(json.loads(source(AVAILABILITY))["files"])
    if in_clean_tree:
        assert len(views) == 3 and not set(views_rule["identifiers"]) & set(views)
        assert len(policy) == 2 and not set(policy_rule["identifiers"]) & set(policy)
    else:
        assert len(views) == 4 and set(views_rule["identifiers"]) <= set(views)
        assert len(policy) == 3 and set(policy_rule["identifiers"]) <= set(policy)
        assert clean_tree.strip_entries(source(VIEWS), views_rule)[1] == 1
        assert clean_tree.strip_entries(source(AVAILABILITY), policy_rule)[1] == 1

    read = _shipped_reader(registry)
    archives = clean_tree.container_identities(containers, read)
    assert len(archives) == 2
    found = clean_tree.identity_hits(read, paths, archives)
    assert found == {entry["path"]: entry["hashes"] for entry in containers["files"]}
    items = [{"path": path, "sha256": hashlib.sha256(read(path)).hexdigest()} for path in paths]
    assert clean_tree.identity_carriers(items, archives) == []


def test_the_rehearsal_build_records_are_left_out() -> None:
    """Nothing pins them, and each names files that do not ship.

    The first two name ART's recommendations by path and SHA-256 (#1677). The later ones list the
    left-out paths, the files of ART's earlier run among them (#2347).
    """
    registry = json.loads((REPO_ROOT / clean_tree.REGISTRY).read_text(encoding="utf-8"))
    rules = {rule["path"]: rule for rule in registry["clean_tree"]["publication_exclusions"]}
    decisions = {"provenance/deposit/clean_tree_build_2026-11-16.json": "#1677",
                 "provenance/deposit/clean_tree_build_2026-11-18.json": "#1677",
                 "provenance/deposit/clean_tree_build_2026-12-24.json": "#2347"}
    records = {path.relative_to(REPO_ROOT).as_posix()
               for path in (REPO_ROOT / "provenance/deposit").glob("clean_tree_build_*.json")}
    assert records <= set(decisions), "a new build record needs a rule in the release scope"
    for name, decision in decisions.items():
        assert rules[name]["decision"] == decision, name
        assert rules[name]["reason"].strip(), name


OUTCOME_VERB = r"(?:pass(?:ed|es|ing)?|met|meets|cleared|clears|satisf(?:ied|ies)|succe(?:eded|eds)|fail(?:ed|s|ing)?)"
GATE = r"inclusion[- ]gate"
GATE_OUTCOME = re.compile(
    rf"\b{OUTCOME_VERB}\b[^.]{{0,60}}\b{GATE}\b|\b{GATE}\b[^.]{{0,30}}\b{OUTCOME_VERB}\b",
    re.IGNORECASE,
)
def _enters(round_number: int) -> re.Pattern[str]:
    """A second sentence form that states an outcome without naming the gate (#1763)."""
    return re.compile(
        rf"\bround[- ]?{round_number}\b[^.]{{0,80}}\b(?:enters|entered|is included in|was included in)\b"
        r"[^.]{0,20}\b(?:manuscript|paper)\b",
        re.IGNORECASE,
    )


ROUND3_ENTERS = _enters(3)
DESIGN_ID = re.compile(r"REE_DBTL3_(\d+)")
#: A fraction that ``STATUS.md`` used to give, written here in parts so this file does not hold it (#1766).
FRACTION = re.compile(r"(?<![\d/.])" + "/".join(("0", str(7 * 10))) + r"(?![\d/.])")


def _shipped_documents() -> dict[str, str]:
    """Every shipped file that is text, with whitespace collapsed so a wrapped sentence still matches.

    No file is exempt, this module included (#1764): the examples below are joined from words, so
    the file states nothing.
    """
    _, paths = _shipped_files()
    documents = {}
    for path in paths:
        data = (REPO_ROOT / path).read_bytes()
        if b"\0" in data:
            continue
        documents[path] = " ".join(data.decode("utf-8", errors="replace").split())
    return documents


def _sentence(*words: str) -> str:
    return " ".join(words)


def test_no_shipped_file_states_the_round3_gate_outcome() -> None:
    """#1672: the outcome is a Round-3 result; the Round-3 records hold it and are left out."""
    documents = _shipped_documents()
    assert "STATUS.md" in documents and "provenance/plans/round3.yaml" in documents
    assert clean_tree.REGISTRY in documents and "justfile" in documents
    assert "tests/test_scripts/test_clean_tree_art_and_round3_residue_1677.py" in documents
    stating = sorted(
        path for path, text in documents.items() if GATE_OUTCOME.search(text) or ROUND3_ENTERS.search(text)
    )
    assert not stating


@pytest.mark.parametrize("words", [
    ("Sample", "seven", "passed", "the", "inclusion", "gate"),
    ("The", "inclusion", "gate", "was", "met", "by", "every", "sample"),
    ("having", "cleared", "an", "-".join(("inclusion", "gate"))),
    ("Sample", "nine", "FAILED", "the", "inclusion", "gate"),
    ("The", "inclusion", "gate", "succeeded"),
])
def test_the_outcome_patterns_catch_the_forms_a_statement_takes(words: tuple[str, ...]) -> None:
    assert GATE_OUTCOME.search(_sentence(*words))


def test_the_second_sentence_form_is_caught() -> None:
    """Checked on a round that does not exist, so this file states nothing about a real one."""
    assert _enters(9).search(_sentence("Round", "9", "enters", "the", "manuscript"))
    assert _enters(9).search(_sentence("round-9", "was", "included", "in", "the", "paper"))
    assert not _enters(9).search(_sentence("Round", "9", "is", "outside", "the", "paper"))


@pytest.mark.parametrize("words", [
    ("The", "inclusion", "gate", "was", "evaluated;", "its", "outcome", "is", "in", "the", "records"),
    ("subject", "to", "a", "pre-specified", "3-part", "inclusion", "gate"),
    ("ART", "is", "in", "the", "paper,", "and", "v16", "is", "out"),
])
def test_the_outcome_patterns_leave_the_pointers_alone(words: tuple[str, ...]) -> None:
    sentence = _sentence(*words)
    assert not GATE_OUTCOME.search(sentence) and not ROUND3_ENTERS.search(sentence)


def test_no_shipped_document_names_a_single_recommended_design() -> None:
    """#1679: the range of design IDs is a naming fact; a single ID points at a recommendation."""
    documents = _shipped_documents()
    named = {path: sorted(set(DESIGN_ID.findall(text)) - {"01", "70"}) for path, text in documents.items()}
    assert not {path: ids for path, ids in named.items() if ids}
    # The fraction is searched for in Markdown pages only: other kept files use the same two
    # numbers for unrelated counts.
    counted = sorted(path for path, text in documents.items() if path.endswith(".md") and FRACTION.search(text))
    assert not counted
