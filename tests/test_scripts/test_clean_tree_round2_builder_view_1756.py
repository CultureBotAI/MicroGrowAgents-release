"""#1756: in the public tree, the Round-2 manifest builder builds the release view.

The deposit carries a release view of the Round-2 manifest: it drops the records of the ART
files that are not in the release and the three claims about ART's recommendations (#1670,
#1745). The shipped builder source held the same records as text. The clean-tree builder now
removes them from the public copy of that source, so a public rebuild gives the view, and the
public copy of the builder states nothing about ART's recommendations that the deposited copy
does not. The private file is unchanged.

The records are located in the syntax tree, never by line number, and the removal must match
the recorded counts exactly.
"""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
import subprocess
import types

import pytest

from scripts.adhoc import build_public_clean_tree_20261116 as clean_tree
from scripts.adhoc import round2_release_view_1805 as release

REPO_ROOT = Path(__file__).resolve().parents[2]
BUILDER_SOURCE = "src/pkg/builder/round2.py"
VIEWS_RECORD = "provenance/deposit/views.json"
IDS = ["ent:secret_file", "claim:secret_claim"]
SOURCE = '''def build():
    entities = []
    E = entities.append
    E(
        entity(
            "ent:kept_file",
            "kept",
        )
    )
    E(
        entity(
            "ent:secret_file",
            "what the file holds",
        )
    )
    generated = [
        "ent:kept_file",
        "ent:secret_file",
    ]
    claims = [
        {
            "claim_id": "claim:kept_claim",
            "claim_text": "names claim:secret_claim in prose only",
        },
        {
            "claim_id": "claim:secret_claim",
            "claim_text": "what was recommended",
            "evidence": [{"entity_ref": "ent:secret_file"}],
        },
    ]
    return entities, generated, claims


def entity(*args):
    return args
'''
COUNTS = {"entity_statements": 1, "activity_statements": 0, "claim_records": 1, "list_references": 1}
RULE: dict = {
    "issue": "#1756",
    "reason": "the public builder builds the release view",
    "path": BUILDER_SOURCE,
    "records": {"source": VIEWS_RECORD, "key": ["view", "dropped_records"]},
    "removed": COUNTS,
    "stale_pins": [],
}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        check=True, capture_output=True, text=True,
    ).stdout.strip()


def _repo(tmp_path: Path, rule: dict | None = RULE, extra: dict[str, str] | None = None,
          source: str = SOURCE) -> tuple[Path, str, Path]:
    registry = {
        "follow_up_paper": {"tracked_paths": [{"path": "scripts/followup.py", "kind": "file"}]},
        "clean_tree": {"record_stripping": rule} if rule else {},
        "kept_in_scope": [],
    }
    files = {
        "LICENSE": "licence\n",
        "scripts/followup.py": "print('left out')\n",
        clean_tree.GENERATOR: "# builder placeholder\n",
        clean_tree.REGISTRY: json.dumps(registry),
        BUILDER_SOURCE: source,
        VIEWS_RECORD: json.dumps({"view": {"dropped_records": IDS}}),
        **(extra or {}),
    }
    repo = tmp_path / "repo"
    for name, text in files.items():
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    _git(repo, "add", "--all")
    _git(repo, "commit", "-q", "-m", "fixture")
    return repo, _git(repo, "rev-parse", "HEAD"), tmp_path / "data-root"


def test_records_are_removed_and_prose_is_kept() -> None:
    stripped, counts = clean_tree.strip_records(SOURCE, IDS)
    assert counts == COUNTS
    namespace: dict = {}
    exec(compile(stripped, "stripped.py", "exec"), namespace)  # noqa: S102 - the fixture above
    entities, generated, claims = namespace["build"]()
    assert [item[0] for item in entities] == ["ent:kept_file"]
    assert generated == ["ent:kept_file"]
    assert [claim["claim_id"] for claim in claims] == ["claim:kept_claim"]
    # A kept record that names a dropped one in prose keeps its text, as the deposit copy does.
    assert "claim:secret_claim" in claims[0]["claim_text"]


@pytest.mark.parametrize("source, message", [
    # A reference the removal does not reach: the identifier survives as a value of its own.
    (SOURCE.replace('"claim_text": "names claim:secret_claim in prose only",',
                    '"claim_text": "kept", "supersedes": "claim:secret_claim",'), "remains"),
    # A record that shares its lines with other code cannot be cut out whole.
    (SOURCE.replace('        "ent:kept_file",\n        "ent:secret_file",\n    ]',
                    '        "ent:kept_file", "ent:secret_file",\n    ]'), "own lines"),
])
def test_a_removal_that_is_not_clean_is_refused(source: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        clean_tree.strip_records(source, IDS)


def test_a_comment_that_names_a_removed_record_is_refused() -> None:
    """#1771: the syntax tree does not hold comments, so they are searched as tokens."""
    source = SOURCE.replace("    generated = [\n", "    # ent:secret_file is listed below\n    generated = [\n")
    with pytest.raises(ValueError, match="comment"):
        clean_tree.strip_records(source, IDS)


def test_the_public_copy_is_stripped_and_the_manifest_says_so(tmp_path: Path) -> None:
    repo, commit, data_root = _repo(tmp_path)
    out = tmp_path / "tree"
    manifest = clean_tree.build(repo, commit, out, data_root, None)

    shipped = (out / BUILDER_SOURCE).read_text(encoding="utf-8")
    assert shipped == clean_tree.strip_records(SOURCE, IDS)[0]
    assert "what was recommended" not in shipped and "what the file holds" not in shipped
    assert manifest["stripped_records"] == {
        "issue": "#1756",
        "reason": RULE["reason"],
        "path": BUILDER_SOURCE,
        "source_sha256": hashlib.sha256(SOURCE.encode()).hexdigest(),
        "records": IDS,
        "removed": COUNTS,
        "stale_pins": [],
    }
    assert clean_tree.verify(out)["clear"] is True
    # The private file is not changed.
    assert (repo / BUILDER_SOURCE).read_text(encoding="utf-8") == SOURCE


def test_a_wrong_recorded_count_is_refused(tmp_path: Path) -> None:
    rule = {**RULE, "removed": {**COUNTS, "list_references": 2}}
    repo, commit, data_root = _repo(tmp_path, rule=rule)
    with pytest.raises(ValueError, match="list_references"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert not (tmp_path / "tree").exists()


def test_a_file_that_holds_the_source_hash_must_be_a_recorded_stale_pin(tmp_path: Path) -> None:
    """The rewrite makes that recorded hash stale; it must be listed, as #1737 requires for masking."""
    digest = hashlib.sha256(SOURCE.encode()).hexdigest()
    inventory = {"provenance/inventory.json": json.dumps({"files": [{"path": BUILDER_SOURCE, "sha256": digest}]})}
    repo, commit, data_root = _repo(tmp_path, extra=inventory)
    with pytest.raises(ValueError, match=r"provenance/inventory\.json"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)

    listed = {**RULE, "stale_pins": ["provenance/inventory.json"]}
    repo2, commit2, data_root2 = _repo(tmp_path / "second", rule=listed, extra=inventory)
    manifest = clean_tree.build(repo2, commit2, tmp_path / "tree2", data_root2, None)
    assert manifest["stripped_records"]["stale_pins"] == ["provenance/inventory.json"]


def test_a_stale_pin_in_upper_case_is_found(tmp_path: Path) -> None:
    digest = hashlib.sha256(SOURCE.encode()).hexdigest().upper()
    repo, commit, data_root = _repo(tmp_path, extra={"provenance/inventory.json": json.dumps({"sha256": digest})})
    with pytest.raises(ValueError, match=r"provenance/inventory\.json"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


def test_a_decided_rule_may_use_the_decision_key(tmp_path: Path) -> None:
    """``issue`` is for a rule the owner has not ruled on; ``decision`` is for one the owner has (#1769)."""
    rule = {key: value for key, value in RULE.items() if key != "issue"} | {"decision": "#1756"}
    repo, commit, data_root = _repo(tmp_path, rule=rule)
    manifest = clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert manifest["stripped_records"]["decision"] == "#1756" and "issue" not in manifest["stripped_records"]


def test_a_misspelt_rule_name_is_refused() -> None:
    """#1771: an unknown name under ``clean_tree`` used to be accepted and its rule ignored."""
    registry = {"follow_up_paper": {"tracked_paths": []}, "clean_tree": {"record_striping": RULE}, "kept_in_scope": []}
    entries = [("100644", "0" * 40, path) for path in ("LICENSE", BUILDER_SOURCE, VIEWS_RECORD)]
    with pytest.raises(ValueError, match="record_striping"):
        clean_tree.plan(entries, registry)


def test_a_listed_stale_pin_that_holds_no_hash_is_refused(tmp_path: Path) -> None:
    rule = {**RULE, "stale_pins": ["LICENSE"]}
    repo, commit, data_root = _repo(tmp_path, rule=rule)
    with pytest.raises(ValueError, match="LICENSE"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


@pytest.mark.parametrize("change, message", [
    ({"issue": "owner"}, "issue"),
    ({"issue": "#1756", "decision": "#1756"}, "one of"),
    ({"reason": ""}, "reason"),
    ({"path": "src/absent.py"}, "absent"),
    ({"records": {"source": "absent.json", "key": ["view", "dropped_records"]}}, "absent"),
    ({"removed": {}}, "removed"),
    # #1771: a rule that removes nothing, a count that is not a count, a pin listed twice.
    ({"removed": {**COUNTS, "entity_statements": 0, "claim_records": 0, "list_references": 0}}, "removed"),
    ({"removed": {**COUNTS, "entity_statements": True}}, "removed"),
    # #1805: the kinds gained activity statements; a rule that counts only the first three is refused.
    ({"removed": {"entity_statements": 1, "claim_records": 1, "list_references": 1}}, "removed"),
    ({"stale_pins": ["LICENSE", "LICENSE"]}, "twice"),
    # #1774: values of the wrong type get a refusal that says so, not a stray error.
    ({"stale_pins": "LICENSE"}, "list of paths"),
    ({"stale_pins": None}, "list of paths"),
    ({"removed": [1, 0, 1, 1]}, "removed"),
    # A date of decision belongs to a rule the owner has decided.
    ({"decided": "2026-11-23"}, "decided"),
])
def test_a_stale_or_unexplained_rule_is_refused(change: dict, message: str) -> None:
    registry = {"follow_up_paper": {"tracked_paths": []}, "clean_tree": {"record_stripping": {**RULE, **change}},
                "kept_in_scope": []}
    entries = [("100644", "0" * 40, path) for path in ("LICENSE", BUILDER_SOURCE, VIEWS_RECORD)]
    with pytest.raises(ValueError, match=message):
        clean_tree.plan(entries, registry)


# --- the real builder ---------------------------------------------------------------------

ROUND2 = "src/microgrowagents/provenance/builder/round2.py"


def _real_rule() -> dict:
    registry = json.loads((REPO_ROOT / clean_tree.REGISTRY).read_text(encoding="utf-8"))
    rule = registry["clean_tree"].get("record_stripping")
    assert rule is not None, "without the rule the public tree ships the builder unstripped (#1756)"
    return rule


def _dropped() -> list[str]:
    rule = _real_rule()
    node = json.loads((REPO_ROOT / rule["records"]["source"]).read_text(encoding="utf-8"))
    for key in rule["records"]["key"]:
        node = node[key]
    return list(node)


def _exact_ids(source: str, ids: list[str]) -> list[str]:
    return [
        node.value
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in ids
    ]


def test_the_rule_names_the_round2_builder_and_the_view_record() -> None:
    rule = _real_rule()
    assert rule["decision"] == "#1756" and rule["decided"] == "2026-11-23" and "issue" not in rule
    assert rule["path"] == ROUND2
    # Since #1805 the dropped records are a tracked list of their own, with a decision for each.
    assert rule["records"] == {"source": release.RECORDS, "key": ["dropped_records"]}
    assert _dropped() == list(release.dropped_ids()) and len(_dropped()) == 10
    assert [entry["path"] for entry in rule["yaml_lists"]] == [
        "provenance/gaps/methanol_ceiling_scope_unknown.yaml",
        "provenance/gaps/metric_heterogeneity_across_layers.yaml",
        "provenance/rounds/round2_gaps.yaml",
        "provenance/rounds/round3_gaps.yaml",
    ]


def test_the_dropped_gaps_file_is_left_out_and_no_other_gap_file_is() -> None:
    """A dropped gap's file must leave the tree, or the public builder refuses an orphan file."""
    registry = json.loads((REPO_ROOT / clean_tree.REGISTRY).read_text(encoding="utf-8"))
    left_out = {rule["path"] for rule in registry["clean_tree"]["publication_exclusions"]}
    gap_files = {path for path in left_out if path.startswith("provenance/gaps/")}
    assert gap_files == {f"provenance/gaps/{name.split(':', 1)[1]}.yaml" for name in _dropped() if name.startswith("gap:")}


def test_the_public_round2_builder_builds_the_release_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Here: strip the tracked source and the tracked YAML lists as the tree builder does, build,
    and compare with the view made from the full build. In the public tree: the shipped files
    are already stripped, and the build carries none of the dropped records."""
    from microgrowagents.provenance import builder
    from microgrowagents.provenance.builder import runtime

    dropped = _dropped()
    source = (REPO_ROOT / ROUND2).read_text(encoding="utf-8")
    round1 = builder.build_round1(builder.build_round0())
    if (REPO_ROOT / clean_tree.MANIFEST).is_file():
        assert _exact_ids(source, dropped) == []
        built = json.loads(json.dumps(builder.build_round2(round1), default=str))
        defined = {record.get(key) for section, key in release.SECTIONS.items() for record in built.get(section) or []}
        assert not defined & set(dropped)
        return

    rule = _real_rule()
    stripped, counts = clean_tree.strip_records(source, dropped)
    assert counts == rule["removed"]
    assert _exact_ids(stripped, dropped) == []
    # The gap store as the public tree has it: the listed YAML files stripped, the dropped gap's file absent.
    listed = {entry["path"]: entry["removed"] for entry in rule["yaml_lists"]}
    store, rounds = tmp_path / "gaps", tmp_path / "rounds"
    store.mkdir()
    rounds.mkdir()
    gone = {f"{name.split(':', 1)[1]}.yaml" for name in dropped if name.startswith("gap:")}
    copies = [(path, store) for path in sorted(runtime.GAP_STORE_DIR.glob("*.yaml")) if path.name not in gone]
    copies += [(path, rounds) for path in runtime.GAP_ROUND_LISTS.values()]
    seen = set()
    for path, folder in copies:
        relative = path.relative_to(REPO_ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        if relative in listed:
            text, removed = clean_tree.strip_yaml_items(text, dropped, relative)
            assert removed == listed[relative], relative
            seen.add(relative)
        (folder / path.name).write_text(text, encoding="utf-8")
    assert seen == set(listed)
    monkeypatch.setattr(runtime, "GAP_STORE_DIR", store)
    monkeypatch.setattr(runtime, "GAP_ROUND_LISTS", {name: rounds / path.name for name, path in runtime.GAP_ROUND_LISTS.items()})
    module = types.ModuleType("microgrowagents.provenance.builder._round2_release_view")
    module.__package__ = "microgrowagents.provenance.builder"
    exec(compile(stripped, "round2_release_view.py", "exec"), module.__dict__)  # noqa: S102 - our own source
    public = json.loads(json.dumps(module.build_round2(round1), default=str))
    monkeypatch.undo()
    view, done = release.release_view(json.loads(json.dumps(builder.build_round2(round1), default=str)))
    assert done["dropped_records"] == dropped
    for manifest in (public, view):
        manifest.pop("generated_at")
    assert public == view


def test_the_recorded_stale_pins_are_the_files_that_hold_the_source_hash() -> None:
    if (REPO_ROOT / clean_tree.MANIFEST).is_file():
        pytest.skip("the public tree holds the stripped source; the builder checked the pins when it built this tree")
    tracked = subprocess.run(["git", "-C", str(REPO_ROOT), "ls-files", "-s", "-z"], capture_output=True, check=False)
    if tracked.returncode != 0 or not tracked.stdout:
        pytest.skip("not a Git checkout")
    entries = []
    for record in tracked.stdout.decode().split("\0"):
        if record:
            meta, path = record.split("\t", 1)
            entries.append((meta.split()[0], "0" * 40, path))
    registry = json.loads((REPO_ROOT / clean_tree.REGISTRY).read_text(encoding="utf-8"))
    kept = [path for mode, _, path in clean_tree.plan(entries, registry)["kept"] if mode != clean_tree.SYMLINK_MODE]
    digest = hashlib.sha256((REPO_ROOT / ROUND2).read_bytes()).hexdigest().encode()
    holders = sorted(path for path in kept if digest in (REPO_ROOT / path).read_bytes().lower())
    assert holders == sorted(_real_rule()["stale_pins"])
