"""#1776/#1777: files a public reader does not have are marked NOT_RELEASED in a deposit copy.

Owner decision of 2026-11-24. The manifests of record mark every file that was on the build
machine ``IN_REPO``. In a deposit copy, a file that is in neither the public tree nor the
deposit gets ``NOT_RELEASED``, so the verifier skips it when it is absent and a reader with
the deposit files gets a pass. The step is separate from the release view (#1756). Fixtures are synthetic.
"""

from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path

import pytest
import yaml

from microgrowagents.provenance.manifest import verify_entity_checksums
from scripts.adhoc import build_public_clean_tree_20261116 as clean_tree
from scripts.adhoc import deposit_copy_availability_1776 as availability

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA = REPO_ROOT / "src/microgrowagents/schema/provenance_manifest.yaml"
SHA = "a" * 64
RELEASED = frozenset({"LICENSE", "data/experimental/raw.csv"})


def _entity(entity_id: str, path: str | None, value: str = "IN_REPO") -> dict:
    record = {"entity_id": entity_id, "availability": value, "sha256": SHA, "size_bytes": 3}
    if path is not None:
        record["path"] = path
    return record


def _manifest() -> dict:
    return {
        "manifest_id": "m:test",
        "entities": [
            _entity("ent:tracked", "LICENSE"),
            _entity("ent:deposited", "data/experimental/raw.csv"),
            _entity("ent:local_output", "outputs/analysis/table.tsv"),
            _entity("ent:local_ignored", "data/designs/matrix.csv", "GITIGNORED"),
            _entity("ent:elsewhere", "gdrive:somewhere", "EXTERNAL"),
            _entity("ent:lost", "outputs/gone.tsv", "NOT_RETAINED"),
            _entity("ent:private", "data/operator/file.xlsx", "COLLABORATOR_PRIVATE"),
        ],
    }


def _values(manifest: dict) -> dict[str, str]:
    return {entity["entity_id"]: entity["availability"] for entity in manifest["entities"]}


def test_only_unreleased_checked_files_are_marked() -> None:
    record = _manifest()
    untouched = copy.deepcopy(record)
    marked, changed = availability.mark_unreleased(record, RELEASED)
    assert record == untouched, "the manifest of record is not modified"
    assert changed == ["ent:local_output", "ent:local_ignored"]
    assert _values(marked) == {
        "ent:tracked": "IN_REPO",
        "ent:deposited": "IN_REPO",
        "ent:local_output": "NOT_RELEASED",
        "ent:local_ignored": "NOT_RELEASED",
        "ent:elsewhere": "EXTERNAL",
        "ent:lost": "NOT_RETAINED",
        "ent:private": "COLLABORATOR_PRIVATE",
    }


def test_identity_fields_of_a_marked_file_are_kept() -> None:
    marked, _ = availability.mark_unreleased(_manifest(), RELEASED)
    entity = next(e for e in marked["entities"] if e["entity_id"] == "ent:local_output")
    assert entity == {**_entity("ent:local_output", "outputs/analysis/table.tsv"),
                      "availability": "NOT_RELEASED"}


def test_a_checked_file_without_a_path_is_refused() -> None:
    record = _manifest()
    record["entities"].append(_entity("ent:no_path", None))
    with pytest.raises(ValueError, match="ent:no_path.*no path"):
        availability.mark_unreleased(record, RELEASED)


def test_a_record_that_already_carries_the_value_is_refused() -> None:
    """The manifests of record never carry it; finding it means the step ran twice."""
    record = _manifest()
    record["entities"][2]["availability"] = "NOT_RELEASED"
    with pytest.raises(ValueError, match="already.*NOT_RELEASED.*ent:local_output"):
        availability.mark_unreleased(record, RELEASED)


def test_a_manifest_without_entities_is_unchanged() -> None:
    marked, changed = availability.mark_unreleased({"manifest_id": "m:index"}, RELEASED)
    assert marked == {"manifest_id": "m:index"} and changed == []


# --- the independent walk ---------------------------------------------------------------


def test_the_walk_accepts_the_step_and_only_the_step() -> None:
    record = _manifest()
    marked, _ = availability.mark_unreleased(record, RELEASED)
    assert availability.availability_differences(record, marked, RELEASED) == []


@pytest.mark.parametrize(
    ("entity_id", "value", "expected"),
    [
        ("ent:tracked", "NOT_RELEASED", "ent:tracked: a released path is marked NOT_RELEASED"),
        ("ent:local_output", "IN_REPO", "ent:local_output: an unreleased path is left IN_REPO"),
        ("ent:elsewhere", "NOT_RELEASED", "ent:elsewhere: EXTERNAL became NOT_RELEASED"),
        ("ent:lost", "IN_REPO", "ent:lost: NOT_RETAINED became IN_REPO"),
    ],
)
def test_the_walk_reports_a_wrong_value(entity_id: str, value: str, expected: str) -> None:
    record = _manifest()
    marked, _ = availability.mark_unreleased(record, RELEASED)
    next(e for e in marked["entities"] if e["entity_id"] == entity_id)["availability"] = value
    assert availability.availability_differences(record, marked, RELEASED) == [expected]


def test_the_walk_reports_a_different_set_of_records() -> None:
    record = _manifest()
    marked, _ = availability.mark_unreleased(record, RELEASED)
    marked["entities"].pop()
    marked["entities"].append(_entity("ent:new", "LICENSE"))
    assert availability.availability_differences(record, marked, RELEASED) == [
        "ent:new: not in the manifest of record",
        "ent:private: missing from the copy",
    ]


def test_the_walk_does_not_share_the_step() -> None:
    """A fault in ``mark_unreleased`` must not be repeated by its check (#1743)."""
    source = Path(availability.__file__).read_text()
    body = source[source.index("def availability_differences"):]
    body = body[: body.index("\ndef ", 1)]
    assert "mark_unreleased(" not in body


# --- what the verifier and the schema make of the value ---------------------------------


def test_the_verifier_skips_an_absent_file_marked_not_released(tmp_path: Path) -> None:
    (tmp_path / "LICENSE").write_bytes(b"abc")
    marked, _ = availability.mark_unreleased(_manifest(), RELEASED)
    status = {r.entity_id: r.status for r in verify_entity_checksums(marked, tmp_path)}
    assert status["ent:local_output"] == "SKIPPED"
    assert status["ent:local_ignored"] == "SKIPPED"
    assert status["ent:deposited"] == "MISSING", "a deposit member the reader lacks is still reported"
    assert status["ent:tracked"] == "MISMATCH", "a file the reader has is still hashed"


def test_before_the_step_the_same_files_are_reported_missing(tmp_path: Path) -> None:
    """The defect of #1777: an unreleased file counts against a public reader."""
    status = {r.entity_id: r.status for r in verify_entity_checksums(_manifest(), tmp_path)}
    assert status["ent:local_output"] == "MISSING" and status["ent:local_ignored"] == "MISSING"


def test_the_schema_defines_the_value() -> None:
    values = yaml.safe_load(SCHEMA.read_text())["enums"]["AvailabilityEnum"]["permissible_values"]
    assert availability.VALUE in values
    assert "public release" in values[availability.VALUE]["description"]
    assert "deposit" in values[availability.VALUE]["description"]


# --- which paths a public reader has ----------------------------------------------------


def test_released_paths_are_the_public_tree_and_the_deposit_members() -> None:
    head = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "--verify", "HEAD"],
                          capture_output=True, check=False)
    if head.returncode != 0 or (REPO_ROOT / clean_tree.MANIFEST).is_file():
        # A built public tree has no history, and once it is committed its own commit holds
        # none of the left-out paths, so the builder's plan cannot be made there (#1788 review).
        pytest.skip("needs the development repository's history and registry")
    released = availability.released_paths(
        REPO_ROOT, "HEAD", ["data/experimental/raw.csv", "outputs/kept/result.tsv"]
    )
    assert "LICENSE" in released and "pyproject.toml" in released
    assert {"data/experimental/raw.csv", "outputs/kept/result.tsv"} <= released
    assert ".claude/settings.json" not in released, "a path the registry leaves out is not public"


def test_released_paths_are_refused_inside_a_built_public_tree(tmp_path: Path) -> None:
    """There the tree's own commit holds no left-out path, so the plan would be wrong."""
    (tmp_path / clean_tree.MANIFEST).write_text("{}")
    with pytest.raises(ValueError, match="development repository"):
        availability.released_paths(tmp_path, "HEAD", [])


def test_member_paths_come_from_the_candidate(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate.json"
    candidate.write_text(json.dumps({"payload_items": [
        {"repository_path": "data/a.csv"}, {"repository_path": "outputs/b.tsv"}]}))
    assert availability.member_paths(candidate) == ["data/a.csv", "outputs/b.tsv"]


def test_a_candidate_without_members_is_refused(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate.json"
    candidate.write_text(json.dumps({"payload_items": []}))
    with pytest.raises(ValueError, match="no payload"):
        availability.member_paths(candidate)


# --- the command, on finished copies ----------------------------------------------------


def _write_copies(directory: Path) -> None:
    from microgrowagents.provenance.manifest import canonical_manifest_sha256

    directory.mkdir()
    round0 = {"manifest_id": "m:dbtl0", "entities": [_entity("ent:r0", "outputs/r0.tsv")]}
    round1 = {
        "manifest_id": "m:dbtl1",
        "derived_from_manifests": [
            {"manifest_id": "m:dbtl0", "sha256": canonical_manifest_sha256(round0)}],
        "entities": [_entity("ent:r1", "data/experimental/raw.csv")],
    }
    round2 = {
        "manifest_id": "m:dbtl2",
        "derived_from_manifests": [
            {"manifest_id": "m:dbtl1", "sha256": canonical_manifest_sha256(round1)}],
        "entities": [_entity("ent:r2", "outputs/r2.tsv"), _entity("ent:r2b", "LICENSE")],
    }
    index = {"round_manifests": [
        {"manifest_id": name, "sha256": canonical_manifest_sha256(structure)}
        for name, structure in (("m:dbtl0", round0), ("m:dbtl1", round1), ("m:dbtl2", round2))]}
    for name, structure in zip(availability.NAMES, (round0, round1, round2, index)):
        (directory / name).write_text(yaml.safe_dump(structure, sort_keys=False))


def test_rewriting_finished_copies_recomputes_the_pins_between_them(tmp_path: Path) -> None:
    from microgrowagents.provenance.manifest import canonical_manifest_sha256

    _write_copies(tmp_path / "copies")
    loaded = {name: yaml.safe_load((tmp_path / "copies" / name).read_text())
              for name in availability.NAMES}
    rewritten, summary = availability.rewrite_copies(loaded, RELEASED)
    assert summary == {
        "round0_manifest.yaml": {"marked": 1, "pins_recomputed": 0},
        "round1_manifest.yaml": {"marked": 0, "pins_recomputed": 1},
        "round2_manifest.yaml": {"marked": 1, "pins_recomputed": 1},
        "campaign_index.yaml": {"marked": 0, "pins_recomputed": 3},
    }
    digest = {name: canonical_manifest_sha256(rewritten[name]) for name in availability.ROUNDS}
    assert rewritten["round1_manifest.yaml"]["derived_from_manifests"][0]["sha256"] == \
        digest["round0_manifest.yaml"]
    assert rewritten["round2_manifest.yaml"]["derived_from_manifests"][0]["sha256"] == \
        digest["round1_manifest.yaml"]
    assert [pin["sha256"] for pin in rewritten["campaign_index.yaml"]["round_manifests"]] == \
        [digest[name] for name in availability.ROUNDS]


def test_a_pin_that_matches_no_copy_is_refused(tmp_path: Path) -> None:
    _write_copies(tmp_path / "copies")
    loaded = {name: yaml.safe_load((tmp_path / "copies" / name).read_text())
              for name in availability.NAMES}
    loaded["round1_manifest.yaml"]["derived_from_manifests"][0]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="round1_manifest.yaml.*matches no copy"):
        availability.rewrite_copies(loaded, RELEASED)


# --- added after the review of the pull request (#1795) ----------------------------------


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (lambda e: e.pop("sha256"), "ent:local_output: sha256 changed"),
        (lambda e: e.update(size_bytes=9), "ent:local_output: size_bytes changed"),
        (lambda e: e.update(path="outputs/other.tsv"), "ent:local_output: path changed"),
    ],
)
def test_the_walk_reports_a_changed_identity_field(change, expected: str) -> None:
    record = _manifest()
    marked, _ = availability.mark_unreleased(record, RELEASED)
    change(next(e for e in marked["entities"] if e["entity_id"] == "ent:local_output"))
    assert availability.availability_differences(record, marked, RELEASED) == [expected]


def test_the_walk_reads_the_path_from_the_record() -> None:
    """A released file moved to an unreleased path in the copy, then marked, is caught."""
    record = _manifest()
    marked, _ = availability.mark_unreleased(record, RELEASED)
    entity = next(e for e in marked["entities"] if e["entity_id"] == "ent:tracked")
    entity.update(path="outputs/moved.tsv", availability="NOT_RELEASED")
    assert availability.availability_differences(record, marked, RELEASED) == [
        "ent:tracked: path changed",
        "ent:tracked: a released path is marked NOT_RELEASED",
    ]


def test_the_walk_reports_a_record_listed_twice() -> None:
    record = _manifest()
    record["entities"].insert(0, _entity("ent:tracked", "outputs/unreleased.tsv"))
    problems = availability.availability_differences(record, copy.deepcopy(record), RELEASED)
    assert "ent:tracked: listed twice in the manifest of record" in problems
    assert "ent:tracked: listed twice in the copy" in problems


def test_identity_problems_compare_what_the_reader_gets() -> None:
    view, _ = availability.mark_unreleased(_manifest(), RELEASED)
    members = {"data/experimental/raw.csv": SHA}
    assert availability.identity_problems(view, members, lambda path: SHA) == []
    assert availability.identity_problems(view, members, lambda path: "c" * 64) == [
        "ent:tracked: its hash differs from the file in the public tree"]
    assert availability.identity_problems(
        view, {"data/experimental/raw.csv": "d" * 64}, lambda path: SHA
    ) == ["ent:deposited: its hash differs from the file in the deposit"]
    assert availability.identity_problems(view, members, lambda path: None) == [
        "ent:tracked: LICENSE is in neither the deposit nor the public tree"]


def test_member_hashes_come_from_the_candidate(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate.json"
    candidate.write_text(json.dumps({"payload_items": [
        {"repository_path": "data/a.csv", "sha256": SHA}]}))
    assert availability.member_hashes(candidate) == {"data/a.csv": SHA}


def test_the_tree_hasher_reads_the_built_tree_when_given_one(tmp_path: Path) -> None:
    import hashlib

    (tmp_path / "LICENSE").write_bytes(b"shipped bytes")
    (tmp_path / clean_tree.MANIFEST).write_text(json.dumps({"source_commit": "c" * 40}))
    hasher = availability.tree_hasher(REPO_ROOT, "c" * 40, tmp_path)
    assert hasher("LICENSE") == hashlib.sha256(b"shipped bytes").hexdigest()
    assert hasher("absent.txt") is None


def test_a_directory_that_is_not_the_tree_of_that_commit_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not a built public tree"):
        availability.tree_hasher(REPO_ROOT, "c" * 40, tmp_path)
    (tmp_path / clean_tree.MANIFEST).write_text(json.dumps({"source_commit": "d" * 40}))
    with pytest.raises(ValueError, match="was built from d{40}, not from c{40}"):
        availability.tree_hasher(REPO_ROOT, "c" * 40, tmp_path)


def _loaded(tmp_path: Path) -> dict:
    _write_copies(tmp_path / "copies")
    return {name: yaml.safe_load((tmp_path / "copies" / name).read_text())
            for name in availability.NAMES}


def test_a_pin_with_the_wrong_manifest_name_is_refused(tmp_path: Path) -> None:
    loaded = _loaded(tmp_path)
    loaded["round2_manifest.yaml"]["derived_from_manifests"][0]["manifest_id"] = "m:other"
    with pytest.raises(ValueError, match="names m:other but carries the digest of m:dbtl1"):
        availability.rewrite_copies(loaded, RELEASED)


def test_a_rewrite_that_changes_anything_else_is_refused(tmp_path: Path, monkeypatch) -> None:
    loaded = _loaded(tmp_path)
    original = availability.mark_unreleased

    def also_reorders(manifest, released):
        marked, changed = original(manifest, released)
        marked["entities"] = list(reversed(marked["entities"]))
        return marked, changed

    monkeypatch.setattr(availability, "mark_unreleased", also_reorders)
    with pytest.raises(ValueError, match="something other than availability"):
        availability.rewrite_copies(loaded, RELEASED)


def test_the_verdict_for_a_reader_changes_with_the_step(tmp_path: Path) -> None:
    """#1777: with the deposit file in place, the unchanged copy fails and the marked one passes."""
    from microgrowagents.provenance.manifest import classify_missing

    copy_as_built = {"entities": [
        _entity("ent:deposited", "data/experimental/raw.csv"),
        _entity("ent:local_design", "data/designs/matrix.csv"),
    ]}
    (tmp_path / "data/experimental").mkdir(parents=True)
    (tmp_path / "data/experimental/raw.csv").write_bytes(b"abc")
    before = classify_missing(verify_entity_checksums(copy_as_built, tmp_path))
    assert before.failed and before.lost == ("ent:local_design",)
    marked, _ = availability.mark_unreleased(copy_as_built, RELEASED)
    after = classify_missing(verify_entity_checksums(marked, tmp_path))
    assert not after.failed and after.lost == ()


def test_the_schema_validates_an_entity_that_carries_the_value() -> None:
    from linkml.validator import Validator
    from linkml.validator.plugins import JsonschemaValidationPlugin

    validator = Validator(str(SCHEMA), validation_plugins=[JsonschemaValidationPlugin(closed=True)])
    entity = {"entity_id": "ent:x", "label": "x", "entity_role": "REPORT",
              "availability": availability.VALUE}
    assert validator.validate(entity, target_class="Entity").results == []
    refused = validator.validate({**entity, "availability": "NOT_A_VALUE"}, target_class="Entity")
    assert refused.results, "an unknown value is still refused"


def _patch_command(monkeypatch) -> None:
    """Stand in for the two things the command asks Git and the builder."""
    monkeypatch.setattr(availability.clean_tree, "_git", lambda *a, **k: b"0" * 40 + b"\n")
    monkeypatch.setattr(availability, "released_paths", lambda *a, **k: RELEASED)
    monkeypatch.setattr(availability, "tree_hasher", lambda *a, **k: (lambda path: SHA))


def _run_command(tmp_path: Path, monkeypatch, *extra: str) -> int:
    _write_copies(tmp_path / "copies")
    candidate = tmp_path / "candidate.json"
    candidate.write_text(json.dumps({"candidate_id": "c-test", "payload_items": [
        {"repository_path": "data/experimental/raw.csv", "sha256": SHA}]}))
    _patch_command(monkeypatch)
    return availability.main(["--copies", str(tmp_path / "copies"), "--candidate",
                              str(candidate), "--commit", "0" * 40, *extra])


def test_the_command_writes_the_copies_and_a_summary(tmp_path: Path, monkeypatch, capsys) -> None:
    out = tmp_path / "out"
    assert _run_command(tmp_path, monkeypatch, "--output", str(out)) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["marked_records"] == 2 and summary["candidate"] == "c-test"
    assert summary["commit"] == "0" * 40
    assert "NOT detected" in summary["tree_identities"], "no built tree was given"
    assert sorted(p.name for p in out.iterdir()) == sorted(availability.NAMES)
    round0 = yaml.safe_load((out / "round0_manifest.yaml").read_text())
    assert round0["entities"][0]["availability"] == "NOT_RELEASED"


def test_the_command_refuses_an_existing_output_directory(tmp_path: Path, monkeypatch) -> None:
    out = tmp_path / "out"
    out.mkdir()
    (out / "keep.txt").write_text("kept")
    with pytest.raises(FileExistsError):
        _run_command(tmp_path, monkeypatch, "--output", str(out))
    assert [p.name for p in out.iterdir()] == ["keep.txt"]


def test_the_command_refuses_a_record_a_reader_cannot_verify(tmp_path: Path, monkeypatch) -> None:
    _write_copies(tmp_path / "copies")
    candidate = tmp_path / "candidate.json"
    candidate.write_text(json.dumps({"payload_items": [
        {"repository_path": "data/experimental/raw.csv", "sha256": "d" * 64}]}))
    _patch_command(monkeypatch)
    with pytest.raises(ValueError, match="a reader cannot verify"):
        availability.main(["--copies", str(tmp_path / "copies"), "--candidate",
                           str(candidate), "--commit", "0" * 40])
