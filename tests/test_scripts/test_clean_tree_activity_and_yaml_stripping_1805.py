"""#1805: the clean-tree builder can remove an activity statement and a YAML list item.

``clean_tree.record_stripping`` removes named records from the public copy of a builder's
source (#1756). Two forms were out of its reach: an ``A(activity("<id>", ...))`` statement,
and an identifier listed in a YAML file as a block-sequence item. Both are added here with
the checks the other forms have. Which records the rule names is not changed.

Every identifier in this module is a placeholder.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess

import pytest

from scripts.adhoc import build_public_clean_tree_20261116 as clean_tree

REPO_ROOT = Path(__file__).resolve().parents[2]
BUILDER_SOURCE = "src/pkg/builder/round2.py"
VIEWS_RECORD = "provenance/deposit/views.json"
GAP_LIST = "provenance/rounds/round2_gaps.yaml"
IDS = ["act:secret_run", "act:secret_step", "ent:secret_file", "gap:secret_gap"]
SOURCE = '''def build():
    entities = []
    activities = []
    E = entities.append
    A = activities.append
    A(
        activity(
            "act:kept_run",
            "kept",
        )
    )
    A(
        activity(
            "act:secret_run",
            "what the run did",
        )
    )
    A(activity("act:secret_step", "one line"))
    E(
        entity(
            "ent:kept_file",
            "kept",
            generated_by="act:kept_run",
        )
    )
    E(
        entity(
            "ent:secret_file",
            "what the file holds",
            generated_by="act:secret_run",
        )
    )
    claims = [
        {
            "claim_id": "claim:kept_claim",
            "claim_text": "mentions act:secret_run in prose only",
            "asserted_by": "act:kept_run",
            "derived_from_activities": [
                "act:kept_run",
                "act:secret_run",
            ],
        },
    ]
    return entities, activities, claims


def entity(*args, **kwargs):
    return args


def activity(*args, **kwargs):
    return args
'''
COUNTS = {"entity_statements": 1, "activity_statements": 2, "claim_records": 0, "list_references": 1}
GAPS = (
    "# Gap membership. This comment names gap:secret_gap and stays as it is.\n"
    "- gap:kept_gap\n"
    "- gap:secret_gap\n"
    "# a comment between two items\n"
    "- gap:other_kept_gap\n"
)
GAPS_STRIPPED = GAPS.replace("- gap:secret_gap\n", "")
RULE: dict = {
    "issue": "#1805",
    "reason": "the public builder builds the release view",
    "path": BUILDER_SOURCE,
    "records": {"source": VIEWS_RECORD, "key": ["view", "dropped_records"]},
    "removed": COUNTS,
    "stale_pins": [],
    "yaml_lists": [{"path": GAP_LIST, "removed": 1}],
}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        check=True, capture_output=True, text=True,
    ).stdout.strip()


def _repo(tmp_path: Path, rule: dict = RULE, extra: dict[str, str] | None = None,
          gaps: bytes = GAPS.encode()) -> tuple[Path, str, Path]:
    registry = {"follow_up_paper": {"tracked_paths": [{"path": "scripts/followup.py", "kind": "file"}]},
                "clean_tree": {"record_stripping": rule}, "kept_in_scope": []}
    files = {
        "LICENSE": "licence\n",
        "scripts/followup.py": "print('left out')\n",
        clean_tree.GENERATOR: "# builder placeholder\n",
        clean_tree.REGISTRY: json.dumps(registry),
        BUILDER_SOURCE: SOURCE,
        VIEWS_RECORD: json.dumps({"view": {"dropped_records": IDS}}),
        **(extra or {}),
    }
    repo = tmp_path / "repo"
    for name, text in files.items():
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    (repo / GAP_LIST).parent.mkdir(parents=True, exist_ok=True)
    (repo / GAP_LIST).write_bytes(gaps)
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    _git(repo, "add", "--all")
    _git(repo, "commit", "-q", "-m", "fixture")
    return repo, _git(repo, "rev-parse", "HEAD"), tmp_path / "data-root"


# --- activity statements ------------------------------------------------------------------


def test_activity_statements_are_removed_in_both_layouts() -> None:
    stripped, counts = clean_tree.strip_records(SOURCE, IDS)
    assert counts == COUNTS
    namespace: dict = {}
    exec(compile(stripped, "stripped.py", "exec"), namespace)  # noqa: S102 - the fixture above
    entities, activities, claims = namespace["build"]()
    assert [item[0] for item in activities] == ["act:kept_run"]
    assert [item[0] for item in entities] == ["ent:kept_file"]
    assert claims[0]["derived_from_activities"] == ["act:kept_run"]
    # A kept record that names a dropped activity in prose keeps its text.
    assert "act:secret_run" in claims[0]["claim_text"]
    assert "what the run did" not in stripped and "one line" not in stripped


def test_the_counts_name_every_kind() -> None:
    assert set(clean_tree.STRIP_KINDS) == set(COUNTS)
    assert set(clean_tree.strip_records(SOURCE, ["ent:secret_file"])[1]) == set(COUNTS)


@pytest.mark.parametrize("source, message", [
    # A kept entity that the dropped activity generated: a single-valued field, not a list entry.
    pytest.param(SOURCE.replace('generated_by="act:kept_run"', 'generated_by="act:secret_run"'), "remains",
                 id="generated_by"),
    # A kept claim that the dropped activity asserted.
    pytest.param(SOURCE.replace('"asserted_by": "act:kept_run"', '"asserted_by": "act:secret_run"'), "remains",
                 id="asserted_by"),
    # An activity statement that shares its line with other code cannot be cut out whole.
    pytest.param(SOURCE.replace('    A(activity("act:secret_step", "one line"))\n',
                                '    A(activity("act:secret_step", "one line")); A(activity("act:other_run", "kept"))\n'),
                 "own lines", id="shared_line"),
    # A comment that names the dropped activity (#1771).
    pytest.param(SOURCE.replace("    claims = [\n", "    # act:secret_run ran before these claims\n    claims = [\n"),
                 "comment", id="comment"),
])
def test_an_activity_removal_that_is_not_clean_is_refused(source: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        clean_tree.strip_records(source, IDS)


def test_an_activity_removal_that_leaves_source_that_does_not_parse_is_refused() -> None:
    source = SOURCE.replace('    A(activity("act:secret_step", "one line"))\n',
                            '    if entities:\n        A(activity("act:secret_step", "one line"))\n')
    compile(source, "source.py", "exec")
    with pytest.raises(SyntaxError):
        clean_tree.strip_records(source, IDS)


# --- YAML list items ----------------------------------------------------------------------

NESTED = (
    "title: lists of gaps\n"
    "rounds:\n"
    "  first:\n"
    "    - gap:kept_gap\n"
    "    - 'gap:secret_gap'   \n"
    "  second:\n"
    "      - \"gap:secret_gap\"\n"
    "      - gap:kept_gap\n"
    "note: gap:secret_gap is mentioned in prose and stays\n"
)


def test_list_items_are_removed_as_whole_lines() -> None:
    stripped, removed = clean_tree.strip_yaml_items(GAPS, IDS, GAP_LIST)
    assert (stripped, removed) == (GAPS_STRIPPED, 1)


def test_quoted_and_indented_items_are_removed_and_prose_is_kept() -> None:
    import yaml

    stripped, removed = clean_tree.strip_yaml_items(NESTED, IDS, GAP_LIST)
    assert removed == 2
    assert yaml.safe_load(stripped) == {
        "title": "lists of gaps",
        "rounds": {"first": ["gap:kept_gap"], "second": ["gap:kept_gap"]},
        "note": "gap:secret_gap is mentioned in prose and stays",
    }
    assert stripped == NESTED.replace("    - 'gap:secret_gap'   \n", "").replace('      - "gap:secret_gap"\n', "")


def test_a_comment_in_the_yaml_file_is_kept_as_it_is() -> None:
    """Unlike a comment in the builder's source (#1771), a YAML comment is not searched."""
    stripped, _ = clean_tree.strip_yaml_items(GAPS, IDS, GAP_LIST)
    assert "# Gap membership. This comment names gap:secret_gap and stays as it is.\n" in stripped
    assert "# a comment between two items\n" in stripped


LISTED = "gaps:\n  - gap:kept_gap\n  - gap:secret_gap\n"


@pytest.mark.parametrize("text", [
    pytest.param(LISTED + "also: [gap:kept_gap, gap:secret_gap]\n", id="inline_flow_list"),
    pytest.param(LISTED + "blocked_by: gap:secret_gap\n", id="mapping_value"),
    pytest.param("gap_id: gap:secret_gap\n" + LISTED, id="own_gap_id"),
    pytest.param(LISTED + "notes:\n  gap:secret_gap: why\n", id="mapping_key"),
    # An item with something else on its line is not removed.
    pytest.param(LISTED + "more:\n  - gap:kept_gap\n  - gap:secret_gap  # why it is listed\n", id="item_with_comment"),
    # An item of a nested sequence shares its line with the outer item.
    pytest.param(LISTED + "pairs:\n  - - gap:secret_gap\n    - gap:kept_gap\n", id="nested_item"),
])
def test_an_identifier_that_remains_as_a_whole_token_is_refused(text: str) -> None:
    with pytest.raises(ValueError, match="remains as a value of its own"):
        clean_tree.strip_yaml_items(text, IDS, GAP_LIST)


def test_stripped_text_that_does_not_parse_is_refused() -> None:
    """The item's scalar runs on to the next line, so the line is not the whole item."""
    import yaml

    text = "gaps:\n  - gap:secret_gap\n    @continued on a second line\n  - gap:kept_gap\n"
    assert yaml.safe_load(text) == {"gaps": ["gap:secret_gap @continued on a second line", "gap:kept_gap"]}
    with pytest.raises(ValueError, match="stripped text does not parse as YAML"):
        clean_tree.strip_yaml_items(text, IDS, GAP_LIST)


def test_a_source_that_does_not_parse_is_refused() -> None:
    with pytest.raises(ValueError, match="source does not parse as YAML"):
        clean_tree.strip_yaml_items("gaps: [gap:kept_gap\n", IDS, GAP_LIST)


@pytest.mark.parametrize("text", [
    pytest.param("gaps:\n  - gap:secret_gap\nother:\n  - gap:kept_gap\n", id="list_under_a_key"),
    pytest.param("# the whole file is one list\n- gap:secret_gap\n", id="whole_file"),
])
def test_a_list_left_empty_is_refused(text: str) -> None:
    """An emptied list means the record that holds it has to go (#1754)."""
    with pytest.raises(ValueError, match="left empty"):
        clean_tree.strip_yaml_items(text, IDS, GAP_LIST)


@pytest.mark.parametrize("text", [
    # A line inside a block scalar looks like an item; removing it changes the scalar.
    pytest.param(LISTED + "description: |\n  The list was:\n  - gap:secret_gap\n  and nothing else.\n",
                 id="block_scalar"),
    # The same inside a quoted scalar that spans lines.
    pytest.param(LISTED + "description: \"The list was:\n  - gap:secret_gap\n  and nothing else.\"\n",
                 id="quoted_scalar"),
])
def test_a_change_beyond_the_removed_items_is_refused(text: str) -> None:
    with pytest.raises(ValueError, match="more than the list items"):
        clean_tree.strip_yaml_items(text, IDS, GAP_LIST)


# --- the rule -----------------------------------------------------------------------------

PIN = "provenance/inventory.json"
LINK = "provenance/rounds/link.yaml"
ENTRIES = [("100644", "0" * 40, path) for path in ("LICENSE", BUILDER_SOURCE, VIEWS_RECORD, GAP_LIST, PIN)]
ENTRIES.append((clean_tree.SYMLINK_MODE, "0" * 40, LINK))


def _plan(change: dict) -> dict:
    registry = {"follow_up_paper": {"tracked_paths": []}, "clean_tree": {"record_stripping": {**RULE, **change}},
                "kept_in_scope": []}
    return clean_tree.plan(ENTRIES, registry)


def test_the_plan_carries_the_yaml_lists() -> None:
    assert _plan({})["record_stripping"]["yaml_lists"] == [{"path": GAP_LIST, "removed": 1}]
    # The part is optional.
    without = {key: value for key, value in RULE.items() if key != "yaml_lists"}
    registry = {"follow_up_paper": {"tracked_paths": []}, "clean_tree": {"record_stripping": without},
                "kept_in_scope": []}
    assert "yaml_lists" not in clean_tree.plan(ENTRIES, registry)["record_stripping"]


@pytest.mark.parametrize("change, message", [
    # The recorded count is a positive integer.
    pytest.param({"yaml_lists": [{"path": GAP_LIST, "removed": 0}]}, "positive count", id="removed_zero"),
    pytest.param({"yaml_lists": [{"path": GAP_LIST, "removed": True}]}, "positive count", id="removed_bool"),
    pytest.param({"yaml_lists": [{"path": GAP_LIST, "removed": "1"}]}, "positive count", id="removed_text"),
    pytest.param({"yaml_lists": [{"path": GAP_LIST}]}, "positive count", id="removed_missing"),
    # A path is named once, is in the tree and is a regular file.
    pytest.param({"yaml_lists": [{"path": GAP_LIST, "removed": 1}, {"path": GAP_LIST, "removed": 1}]}, "listed twice", id="listed_twice"),
    pytest.param({"yaml_lists": [{"path": "provenance/rounds/absent.yaml", "removed": 1}]}, "absent from the tree", id="absent"),
    pytest.param({"yaml_lists": [{"path": LINK, "removed": 1}]}, "names a symlink", id="symlink"),
    # The builder and the stale pins have their own handling.
    pytest.param({"yaml_lists": [{"path": BUILDER_SOURCE, "removed": 1}]}, "stripped builder or a stale pin", id="is_the_builder"),
    pytest.param({"stale_pins": [PIN], "yaml_lists": [{"path": PIN, "removed": 1}]}, "stripped builder or a stale pin", id="is_a_stale_pin"),
    # Values of the wrong type get a refusal that says so.
    pytest.param({"yaml_lists": {"path": GAP_LIST, "removed": 1}}, "yaml_lists must be a list", id="not_a_list"),
    pytest.param({"yaml_lists": [GAP_LIST]}, "yaml_lists must be a list", id="not_rules"),
    pytest.param({"yaml_lists": None}, "yaml_lists must be a list", id="null"),
    # Every kind has a count, the new one too.
    pytest.param({"removed": {"entity_statements": 1, "claim_records": 0, "list_references": 1}}, "removed must give a count", id="three_kinds"),
])
def test_a_rule_with_a_bad_yaml_list_is_refused(change: dict, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        _plan(change)


# --- the build ----------------------------------------------------------------------------


def test_the_public_copy_of_the_list_is_stripped_and_the_manifest_says_so(tmp_path: Path) -> None:
    repo, commit, data_root = _repo(tmp_path)
    out = tmp_path / "tree"
    manifest = clean_tree.build(repo, commit, out, data_root, None)

    assert (out / GAP_LIST).read_text(encoding="utf-8") == GAPS_STRIPPED
    assert (out / BUILDER_SOURCE).read_text(encoding="utf-8") == clean_tree.strip_records(SOURCE, IDS)[0]
    assert manifest["stripped_records"] == {
        "issue": "#1805",
        "reason": RULE["reason"],
        "path": BUILDER_SOURCE,
        "source_sha256": hashlib.sha256(SOURCE.encode()).hexdigest(),
        "records": IDS,
        "removed": COUNTS,
        "stale_pins": [],
        "yaml_lists": [{"path": GAP_LIST, "removed": 1}],
    }
    listed = {item["path"]: item for item in manifest["files"]}
    assert listed[GAP_LIST]["sha256"] == hashlib.sha256(GAPS_STRIPPED.encode()).hexdigest()
    assert clean_tree.verify(out)["clear"] is True
    # The private file is not changed.
    assert (repo / GAP_LIST).read_text(encoding="utf-8") == GAPS


def test_a_rule_without_yaml_lists_records_none(tmp_path: Path) -> None:
    rule = {key: value for key, value in RULE.items() if key != "yaml_lists"}
    repo, commit, data_root = _repo(tmp_path, rule=rule)
    out = tmp_path / "tree"
    manifest = clean_tree.build(repo, commit, out, data_root, None)
    assert "yaml_lists" not in manifest["stripped_records"]
    assert (out / GAP_LIST).read_text(encoding="utf-8") == GAPS


def test_a_wrong_recorded_item_count_is_refused(tmp_path: Path) -> None:
    rule = {**RULE, "yaml_lists": [{"path": GAP_LIST, "removed": 2}]}
    repo, commit, data_root = _repo(tmp_path, rule=rule)
    with pytest.raises(ValueError, match="removed 1 list item"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert not (tmp_path / "tree").exists()


def test_a_list_file_that_is_not_utf8_is_refused(tmp_path: Path) -> None:
    repo, commit, data_root = _repo(tmp_path, gaps=GAPS.encode() + "# caf\u00e9\n".encode("latin-1"))
    with pytest.raises(ValueError, match="not UTF-8"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert not (tmp_path / "tree").exists()


@pytest.mark.parametrize("upper", [False, True])
def test_a_list_file_pinned_by_hash_is_refused(tmp_path: Path, upper: bool) -> None:
    """The public copy has other bytes, so a shipped file that holds the source hash would go stale (#1737)."""
    digest = hashlib.sha256(GAPS.encode()).hexdigest()
    inventory = {PIN: json.dumps({"files": [{"path": GAP_LIST, "sha256": digest.upper() if upper else digest}]})}
    repo, commit, data_root = _repo(tmp_path, extra=inventory)
    with pytest.raises(ValueError, match=r"pinned by hash in \['provenance/inventory\.json'\]"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert not (tmp_path / "tree").exists()


# --- the real builder ---------------------------------------------------------------------

ROUND2 = "src/microgrowagents/provenance/builder/round2.py"
#: The last commit whose tree builder had three forms only.
BEFORE = "f9b5bcc194c0dcb39e6aa3fad797b182b58cd3c9"


def test_the_real_builder_strips_to_the_same_text_as_before_the_new_forms(tmp_path: Path) -> None:
    """The new forms change no byte of the public builder while the identifiers need none of them.

    The tree builder of the commit before this change is read from Git and run on the same
    source and identifiers. Limits: it needs that commit, so it is skipped in the public tree
    and in a shallow clone. Once the identifiers name a record that only a new form removes,
    the old builder refuses and there is nothing to compare.
    """
    if (REPO_ROOT / clean_tree.MANIFEST).is_file():
        pytest.skip("the public tree holds the stripped source and no history")
    shown = subprocess.run(["git", "-C", str(REPO_ROOT), "show", f"{BEFORE}:{clean_tree.GENERATOR}"],
                           capture_output=True, check=False)
    if shown.returncode != 0:
        pytest.skip("the commit before the change is not in this checkout")
    old_path = tmp_path / "tree_builder_before.py"
    old_path.write_bytes(shown.stdout)
    spec = importlib.util.spec_from_file_location("tree_builder_before", old_path)
    assert spec is not None and spec.loader is not None
    before = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(before)
    assert before.STRIP_KINDS == ("entity_statements", "claim_records", "list_references")

    rule = json.loads((REPO_ROOT / clean_tree.REGISTRY).read_text(encoding="utf-8"))["clean_tree"]["record_stripping"]
    node = json.loads((REPO_ROOT / rule["records"]["source"]).read_text(encoding="utf-8"))
    for key in rule["records"]["key"]:
        node = node[key]
    source = (REPO_ROOT / ROUND2).read_text(encoding="utf-8")
    try:
        old_text, old_counts = before.strip_records(source, list(node))
    except ValueError:
        pytest.skip("the identifiers now name a record that the old builder cannot remove")
    new_text, new_counts = clean_tree.strip_records(source, list(node))
    assert new_text == old_text
    assert new_counts == {**old_counts, "activity_statements": 0}


# --- #1811: a list of a kept record that stripping would empty ---------------------------


EMPTIED = '''def build():
    activities = []
    A = activities.append
    A(
        activity(
            "act:kept_run",
            "kept",
            used=[
                "ent:secret_file",
            ],
        )
    )
    return activities
'''


def test_a_list_of_a_kept_record_that_would_be_emptied_is_refused() -> None:
    """The YAML stripper and the release view refuse this case; the source stripper does too."""
    with pytest.raises(ValueError, match="a list of a kept record would be left empty"):
        clean_tree.strip_records(EMPTIED, IDS)


def test_a_list_inside_a_removed_record_goes_with_it() -> None:
    source = EMPTIED.replace('"act:kept_run"', '"act:secret_run"')
    stripped, counts = clean_tree.strip_records(source, IDS)
    assert counts["activity_statements"] == 1 and counts["list_references"] == 0
    assert "ent:secret_file" not in stripped


def test_a_list_that_keeps_an_item_is_pruned_not_refused() -> None:
    source = EMPTIED.replace('                "ent:secret_file",\n', '                "ent:kept_file",\n                "ent:secret_file",\n')
    stripped, counts = clean_tree.strip_records(source, IDS)
    assert counts["list_references"] == 1 and '"ent:kept_file"' in stripped
