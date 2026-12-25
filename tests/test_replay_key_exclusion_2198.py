"""Declared key exclusions and bound source files for replay receipts (#2198).

Two round-2 modality sidecars stopped re-rendering byte-identical after #2089 rewrote
two attribution texts in the modality registry. The recorded July files stay the frozen
record. A replay may leave out a declared list of keys for a declared output, compares
everything else exactly, and names the keys in its receipt. A replay that declares bound
source files records their digest, so a later edit to one of them marks the receipt
STALE. Activities that declare neither behave exactly as before.

The fixtures are synthetic YAML written into a scratch repository root; no recorded
attribution text is used.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from microgrowagents.provenance import replay_code
from microgrowagents.provenance.builder import assembly

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import run_provenance_replay as harness  # noqa: E402
import verify_provenance_manifest as verifier  # noqa: E402

RECORDED = (
    "modality_id: mod:example\n"
    "wavelength_nm: 600.0\n"
    "wavelength_evidence:\n"
    "  evidence_class: ATTESTED_BY_PARTICIPANT\n"
    "  basis: >-\n"
    "    first wording of the basis\n"
    "  attributed_by: first attribution\n"
)
REWORDED = RECORDED.replace("first wording", "second wording").replace(
    "first attribution", "second attribution"
)
BOTH_KEYS = ["wavelength_evidence.basis", "wavelength_evidence.attributed_by"]


@pytest.fixture
def fake_repo(tmp_path, monkeypatch):
    """A scratch repository root the harness operates on, with backups isolated."""
    (tmp_path / "outputs" / "d").mkdir(parents=True)
    monkeypatch.setattr(harness, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(harness, "BACKUP_ROOT", tmp_path / "_backups")
    return tmp_path


def _step(command: str, method: str = "BYTEWISE") -> SimpleNamespace:
    return SimpleNamespace(activity_id="act:test", label="test", command=command,
                           comparison_method=method)


def _record(repo: Path, relative: str, text: str) -> dict:
    path = repo / relative
    path.write_text(text)
    return {"path": relative, "sha256": harness.sha256_file(path)}


def _write_command(relative: str, text: str) -> str:
    """A shell command that rewrites one file with the given text."""
    escaped = text.replace("'", "'\\''")
    return f"printf '%s' '{escaped}' > {relative}"


def _run(repo: Path, new_text: str, *, exclusions=None, recorded: str = RECORDED,
         path: str = "outputs/d/measurement_modality.yaml"):
    entities = {"ent:sidecar": _record(repo, path, recorded)}
    replay: dict = {"expected_outputs": ["ent:sidecar"]}
    if exclusions is not None:
        replay["key_exclusions"] = exclusions
    return harness.run_step(_step(_write_command(path, new_text)), entities, replay,
                            timeout=30, dry_run=False)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _exclusion(keys=BOTH_KEYS, entity="ent:sidecar", pin: str | None = None):
    """One declared exclusion, pinned by default to the synthetic recorded sidecar."""
    return [{"entity": entity, "keys": list(keys), "reason": "synthetic fixture",
             "recorded_sha256": pin or _sha(RECORDED)}]


# --- key exclusion -----------------------------------------------------------------


def test_declared_keys_let_a_sidecar_verify_when_only_they_differ(fake_repo):
    result = _run(fake_repo, REWORDED, exclusions=_exclusion())
    assert result.status == "VERIFIED", result
    (output,) = result.outputs
    assert output.status == "MATCH"
    assert output.excluded_keys == BOTH_KEYS
    assert all(key in output.detail for key in BOTH_KEYS)


def test_without_a_declaration_the_same_difference_fails(fake_repo):
    result = _run(fake_repo, REWORDED)
    assert result.status == "FAILED", result
    assert result.outputs[0].excluded_keys == []


def test_one_declared_key_is_not_enough_when_two_differ(fake_repo):
    """The Nd sidecar's redacted_keys list holds attributed_by only (#2198)."""
    result = _run(fake_repo, REWORDED,
                  exclusions=_exclusion(["wavelength_evidence.attributed_by"]))
    assert result.status == "FAILED", result
    assert "wavelength_evidence.basis" in result.outputs[0].detail


def test_an_undeclared_difference_fails_and_reports_key_names_only(fake_repo):
    changed = REWORDED.replace("600.0", "650.0")
    result = _run(fake_repo, changed, exclusions=_exclusion())
    assert result.status == "FAILED", result
    detail = result.outputs[0].detail
    assert "wavelength_nm" in detail
    assert "600" not in detail and "650" not in detail
    assert "wording" not in detail and "attribution" not in detail


def test_numbers_compare_exactly_under_an_exclusion(fake_repo):
    changed = REWORDED.replace("600.0", "600.0000001")
    result = _run(fake_repo, changed, exclusions=_exclusion())
    assert result.status == "FAILED", result


def test_a_declared_key_missing_from_the_recorded_file_fails(fake_repo):
    result = _run(fake_repo, REWORDED,
                  exclusions=_exclusion(BOTH_KEYS + ["wavelength_evidence.typo"]))
    assert result.status == "FAILED", result
    assert "wavelength_evidence.typo" in result.outputs[0].detail


def test_the_pre_replay_copy_must_be_the_recorded_file(fake_repo):
    path = "outputs/d/measurement_modality.yaml"
    entities = {"ent:sidecar": _record(fake_repo, path, RECORDED)}
    (fake_repo / path).write_text(REWORDED)  # the file on disk is no longer the record
    replay = {"expected_outputs": ["ent:sidecar"], "key_exclusions": _exclusion()}
    result = harness.run_step(_step(_write_command(path, REWORDED)), entities, replay,
                              timeout=30, dry_run=False)
    assert result.status == "FAILED", result
    assert "recorded_sha256" in result.outputs[0].detail


def test_an_exclusion_on_a_table_is_refused_before_it_runs(fake_repo):
    """Even when the table's bytes would match, the declaration itself is wrong (#2217)."""
    table, text = "outputs/d/table.tsv", "a\tb\n1\t2\n"
    marker = fake_repo / "ran.txt"
    entities = {"ent:sidecar": _record(fake_repo, table, text)}
    replay = {"expected_outputs": ["ent:sidecar"],
              "key_exclusions": _exclusion(["b"], pin=_sha(text))}
    result = harness.run_step(_step(f"touch {marker} && " + _write_command(table, text)),
                              entities, replay, timeout=30, dry_run=False)
    assert result.status == "ERROR", result
    assert not marker.exists()
    assert "YAML or JSON" in result.message


def test_a_changed_record_on_disk_fails_even_when_the_july_bytes_come_back(fake_repo):
    """The pre-replay copy must carry the pin before anything else is compared (#2217)."""
    path = "outputs/d/measurement_modality.yaml"
    entities = {"ent:sidecar": _record(fake_repo, path, RECORDED)}
    (fake_repo / path).write_text(REWORDED)  # the record on disk was overwritten
    replay = {"expected_outputs": ["ent:sidecar"], "key_exclusions": _exclusion()}
    result = harness.run_step(_step(_write_command(path, RECORDED)), entities, replay,
                              timeout=30, dry_run=False)
    assert result.status == "FAILED", result
    assert "recorded_sha256" in result.outputs[0].detail


def test_an_exclusion_applies_to_its_own_output_only(fake_repo):
    sidecar, table = "outputs/d/measurement_modality.yaml", "outputs/d/table.tsv"
    entities = {
        "ent:sidecar": _record(fake_repo, sidecar, RECORDED),
        "ent:table": _record(fake_repo, table, "a\tb\n1\t2\n"),
    }
    command = (_write_command(sidecar, REWORDED) + " && "
               + _write_command(table, "a\tb\n1\t3\n"))
    replay = {"expected_outputs": ["ent:sidecar", "ent:table"],
              "key_exclusions": _exclusion()}
    result = harness.run_step(_step(command), entities, replay, timeout=30, dry_run=False)
    assert result.status == "FAILED", result
    by_entity = {o.entity_id: o for o in result.outputs}
    assert by_entity["ent:sidecar"].status == "MATCH"
    assert by_entity["ent:table"].status == "MISMATCH"
    assert by_entity["ent:table"].excluded_keys == []


def test_a_byte_identical_output_needs_no_exclusion(fake_repo):
    result = _run(fake_repo, RECORDED, exclusions=_exclusion())
    assert result.status == "VERIFIED", result
    assert result.outputs[0].detail == "bytewise identical"
    assert result.outputs[0].excluded_keys == []


# --- review of PR #2199: the comparison itself (#2202, #2204, #2205, #2207-#2209) -----


def test_a_rerendered_file_on_disk_does_not_move_the_baseline(fake_repo):
    """The manifest hashes the file on disk; the exclusion compares with the pin (#2202).

    Here the sidecar on disk was re-rendered before the manifest was rebuilt, so the
    entity's sha256 is the re-rendered file's. A replay that repeats it must not verify.
    """
    result = _run(fake_repo, REWORDED, recorded=REWORDED, exclusions=_exclusion())
    assert result.status == "FAILED", result
    assert "recorded_sha256" in result.outputs[0].detail


def test_the_receipt_names_the_record_it_compared_with(fake_repo):
    result = _run(fake_repo, REWORDED, exclusions=_exclusion())
    assert result.status == "VERIFIED", result
    assert result.outputs[0].recorded_sha256 == _sha(RECORDED)


def test_a_duplicate_key_in_the_regenerated_file_fails(fake_repo):
    """PyYAML keeps the last of two keys; a line reader takes the first (#2204)."""
    doubled = REWORDED.replace("wavelength_nm: 600.0\n",
                               "wavelength_nm: 650.0\nwavelength_nm: 600.0\n")
    result = _run(fake_repo, doubled, exclusions=_exclusion())
    assert result.status == "FAILED", result
    assert "650" not in result.outputs[0].detail
    assert "DuplicateKeyError" in result.outputs[0].detail


def test_a_duplicate_member_in_a_json_output_fails(fake_repo):
    recorded = json.dumps({"modality_id": "mod:example",
                           "wavelength_evidence": {"basis": "a", "attributed_by": "a"}})
    doubled = ('{"modality_id": "mod:other", "modality_id": "mod:example", '
               '"wavelength_evidence": {"basis": "b", "attributed_by": "b"}}')
    result = _run(fake_repo, doubled, recorded=recorded, path="outputs/d/sidecar.json",
                  exclusions=_exclusion(pin=_sha(recorded)))
    assert result.status == "FAILED", result
    assert "DuplicateKeyError" in result.outputs[0].detail


def test_an_added_key_is_counted_not_named(fake_repo):
    """A key found only in the regenerated file may be text; it never reaches a detail (#2205)."""
    added = REWORDED + "hidden phrase from a rendering error: 1\n"
    result = _run(fake_repo, added, exclusions=_exclusion())
    assert result.status == "FAILED", result
    assert "hidden" not in result.outputs[0].detail
    assert "hidden" not in result.message
    assert "1 key(s) not in the recorded file" in result.outputs[0].detail


def test_yaml_anchors_are_refused(fake_repo):
    """Anchors are refused outright (#2207); here only the refusal can fail the file (#2222).

    The aliased value is the same in both files and only the declared key differs, so the
    comparison alone would pass.
    """
    recorded = "level: &x 1\nagain: *x\nevidence:\n  basis: first\n"
    changed = "level: &x 1\nagain: *x\nevidence:\n  basis: second\n"
    result = _run(fake_repo, changed, recorded=recorded,
                  exclusions=_exclusion(["evidence.basis"], pin=_sha(recorded)))
    assert result.status == "FAILED", result
    assert "AnchorOrAliasError" in result.outputs[0].detail


def test_a_yaml_merge_key_is_refused(fake_repo):
    recorded = "level: {a: 1}\nevidence:\n  basis: first\n"
    changed = "level:\n  <<: {a: 1}\nevidence:\n  basis: second\n"
    result = _run(fake_repo, changed, recorded=recorded,
                  exclusions=_exclusion(["evidence.basis"], pin=_sha(recorded)))
    assert result.status == "FAILED", result
    assert "AnchorOrAliasError" in result.outputs[0].detail


@pytest.mark.parametrize("tagged", [
    "wavelength_nm: !!float {=: 600.0, extra: ignored}\n",  # members after = are dropped
    "wavelength_nm: !!float 600.0\n",
    "wavelength_nm: !!set {a: null}\n",
])
def test_an_explicit_yaml_tag_is_refused(fake_repo, tagged):
    """Tag constructs bypass the strict mapping check and the type check (#2216)."""
    changed = REWORDED.replace("wavelength_nm: 600.0\n", tagged)
    result = _run(fake_repo, changed, exclusions=_exclusion())
    assert result.status == "FAILED", result
    assert "ExplicitTagError" in result.outputs[0].detail


def test_a_recorded_file_that_cannot_be_loaded_strictly_fails(fake_repo):
    recorded = RECORDED + "modality_id: mod:example\n"
    result = _run(fake_repo, REWORDED, recorded=recorded,
                  exclusions=_exclusion(pin=_sha(recorded)))
    assert result.status == "FAILED", result
    assert "the recorded file cannot be compared: DuplicateKeyError" in result.outputs[0].detail


def test_a_timestamp_with_a_different_offset_differs(fake_repo):
    """Two offsets for one instant compare equal as datetimes (#2220)."""
    recorded = RECORDED + "rendered_at: 2026-07-31T12:00:00Z\n"
    changed = REWORDED + "rendered_at: 2026-07-31T14:00:00+02:00\n"
    result = _run(fake_repo, changed, recorded=recorded,
                  exclusions=_exclusion(pin=_sha(recorded)))
    assert result.status == "FAILED", result
    assert "rendered_at" in result.outputs[0].detail


@pytest.mark.parametrize("recorded_tail, changed_tail, where", [
    ("counts: [1, 2]\n", "counts: [1, 2.0]\n", "counts[1]"),
    ("counts: [1, 2]\n", "counts: [1]\n", "counts"),
    ("flag: 1\n", "flag: true\n", "flag"),
    ("scale: 0.0\n", "scale: -0.0\n", "scale"),
])
def test_leaves_compare_by_type_and_value(fake_repo, recorded_tail, changed_tail, where):
    recorded = RECORDED + recorded_tail
    result = _run(fake_repo, REWORDED + changed_tail, recorded=recorded,
                  exclusions=_exclusion(pin=_sha(recorded)))
    assert result.status == "FAILED", result
    assert where in result.outputs[0].detail


def test_a_declared_key_dropped_from_the_regenerated_file_fails(fake_repo):
    dropped = REWORDED.replace("  attributed_by: second attribution\n", "")
    result = _run(fake_repo, dropped, exclusions=_exclusion())
    assert result.status == "FAILED", result
    assert "absent from the regenerated file" in result.outputs[0].detail


def test_a_declared_key_that_changes_type_fails(fake_repo):
    """The evidence schema requires a string basis (#2208)."""
    retyped = REWORDED.replace("  attributed_by: second attribution\n",
                               "  attributed_by: [a, b]\n")
    result = _run(fake_repo, retyped, exclusions=_exclusion())
    assert result.status == "FAILED", result
    assert "changed type" in result.outputs[0].detail


def test_a_mapping_key_that_is_not_a_string_is_refused(fake_repo):
    """``{1: x}`` and ``{true: x}`` look up as equal in Python (#2209)."""
    recorded = RECORDED + "counts:\n  1: x\n"
    changed = REWORDED + "counts:\n  true: x\n"
    result = _run(fake_repo, changed, recorded=recorded,
                  exclusions=_exclusion(pin=_sha(recorded)))
    assert result.status == "FAILED", result
    assert "NonStringKeyError" in result.outputs[0].detail


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_a_non_standard_json_constant_is_refused(fake_repo, constant):
    recorded = '{"wavelength_evidence": {"basis": 1.5, "attributed_by": "a"}, "n": 1}'
    changed = ('{"wavelength_evidence": {"basis": %s, "attributed_by": "b"}, "n": 1}'
               % constant)
    result = _run(fake_repo, changed, recorded=recorded, path="outputs/d/sidecar.json",
                  exclusions=_exclusion(pin=_sha(recorded)))
    assert result.status == "FAILED", result
    assert "NonStandardConstantError" in result.outputs[0].detail


# --- review of PR #2199: declarations the runner must refuse (#2206, #2210, #2213) ----


def _refused(repo: Path, replay_extra: dict, entities_extra: dict | None = None):
    """Run a step whose command would leave a marker, and return (result, marker)."""
    path = "outputs/d/measurement_modality.yaml"
    marker = repo / "ran.txt"
    entities = {"ent:sidecar": _record(repo, path, RECORDED), **(entities_extra or {})}
    replay = {"expected_outputs": list(entities), **replay_extra}
    command = f"touch {marker} && " + _write_command(path, REWORDED)
    result = harness.run_step(_step(command), entities, replay, timeout=30, dry_run=False)
    return result, marker


def test_an_unreadable_bound_source_stops_the_replay_before_it_runs(fake_repo):
    result, marker = _refused(fake_repo, {"key_exclusions": _exclusion(),
                                          "bound_source_files": ["src/pkg/absent.yaml"]})
    assert result.status == "ERROR", result
    assert not marker.exists()
    assert "bound source" in result.message


@pytest.mark.parametrize("change, words", [
    ({"keys": []}, "no keys"),
    ({"keys": [""]}, "dotted path"),  # #2223
    ({"keys": ["wavelength_evidence..basis"]}, "dotted path"),  # #2223
    ({"recorded_sha256": None}, "recorded_sha256"),
    ({"recorded_sha256": "abc"}, "recorded_sha256"),
    ({"entity": "ent:elsewhere"}, "expected_outputs"),
])
def test_a_malformed_exclusion_stops_the_replay_before_it_runs(fake_repo, change, words):
    (exclusion,) = _exclusion()
    result, marker = _refused(fake_repo, {"key_exclusions": [{**exclusion, **change}]})
    assert result.status == "ERROR", result
    assert not marker.exists()
    assert words in result.message


def test_an_output_declared_twice_stops_the_replay_before_it_runs(fake_repo):
    """Two exclusions for one output used to collapse silently to the last (#2219)."""
    result, marker = _refused(fake_repo, {"key_exclusions": _exclusion() + _exclusion(
        ["wavelength_evidence.basis"])})
    assert result.status == "ERROR", result
    assert not marker.exists()
    assert "more than once" in result.message


def test_a_malformed_exclusion_is_refused_in_a_dry_run_too(fake_repo):
    (exclusion,) = _exclusion()
    path = "outputs/d/measurement_modality.yaml"
    entities = {"ent:sidecar": _record(fake_repo, path, RECORDED)}
    replay = {"expected_outputs": ["ent:sidecar"], "key_exclusions": [{**exclusion, "keys": []}]}
    result = harness.run_step(_step("true"), entities, replay, timeout=30, dry_run=True)
    assert result.status == "ERROR", result


def test_a_refused_exclusion_still_records_its_declaration_and_digest(fake_repo):
    """So the stamp reads FAILED with the refusal, not an unverifiable binding (#2221)."""
    _bound_repo(fake_repo)
    (exclusion,) = _exclusion()
    declared = [{**exclusion, "recorded_sha256": "abc"}]
    result, _marker = _refused(fake_repo, {"key_exclusions": declared,
                                           "bound_source_files": [REGISTRY]})
    assert result.status == "ERROR", result
    assert result.bound_sources_sha256 == replay_code.bound_sources_sha256([REGISTRY], fake_repo)
    assert result.key_exclusions == replay_code.exclusion_declaration(declared)


def test_run_step_records_the_exclusion_declaration(fake_repo):
    """The receipt carries what it ran under, without the reason text (#2215)."""
    result = _run(fake_repo, REWORDED, exclusions=_exclusion(list(reversed(BOTH_KEYS))))
    assert result.status == "VERIFIED", result
    assert result.key_exclusions == [{"entity": "ent:sidecar", "keys": sorted(BOTH_KEYS),
                                      "recorded_sha256": _sha(RECORDED)}]


def test_an_exclusion_on_an_output_without_a_path_stops_the_replay(fake_repo):
    result, marker = _refused(
        fake_repo, {"key_exclusions": _exclusion(entity="ent:pathless")},
        {"ent:pathless": {"sha256": _sha(RECORDED)}})
    assert result.status == "ERROR", result
    assert not marker.exists()
    assert "path" in result.message


# --- bound source files ------------------------------------------------------------


REGISTRY = "src/pkg/registry.yaml"
COMMAND = "uv run python scripts/produce.py"


def _bound_repo(root: Path) -> None:
    for relative, content in (("scripts/produce.py", "pass\n"), (REGISTRY, "records: []\n")):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def _stamp(monkeypatch, root: Path, outcome: dict, bound: list[str] | None,
           exclusions: list[dict] | None = None) -> dict:
    monkeypatch.setattr(assembly, "REPO_ROOT", root)
    monkeypatch.setattr(assembly, "_REPLAY", {"act:test": outcome})
    spec: dict = {"command": COMMAND, "verification_status": "NOT_ATTEMPTED",
                  "expected_outputs": ["ent:output"]}
    if bound is not None:
        spec["bound_source_files"] = bound
    if exclusions is not None:
        spec["key_exclusions"] = exclusions
    record: dict[str, Any] = {
        "entities": [{"entity_id": "ent:output", "path": "outputs/result.txt"}],
        "activities": [{"activity_id": "act:test", "replay": spec}],
    }
    assembly.stamp_replay_outcomes(record)
    return spec  # stamped in place


def _outcome(root: Path, *, sources: bool = True) -> dict:
    outcome = {"command": COMMAND, "status": "VERIFIED",
               "code_sha256": replay_code.command_code_sha256(COMMAND, root),
               "code_hash_scheme": replay_code.CODE_HASH_SCHEME}
    if sources:
        outcome["bound_source_files"] = [REGISTRY]
        outcome["bound_sources_sha256"] = replay_code.bound_sources_sha256([REGISTRY], root)
    return outcome


def test_the_writer_and_the_stamp_share_one_source_digest():
    assert harness.bound_sources_sha256 is replay_code.bound_sources_sha256


def test_a_receipt_with_matching_bound_sources_stays_verified(tmp_path, monkeypatch):
    _bound_repo(tmp_path)
    spec = _stamp(monkeypatch, tmp_path, _outcome(tmp_path), [REGISTRY])
    assert spec["verification_status"] == "VERIFIED"
    assert "known_obstacles" not in spec


def test_editing_a_bound_source_marks_the_receipt_stale(tmp_path, monkeypatch):
    _bound_repo(tmp_path)
    outcome = _outcome(tmp_path)
    (tmp_path / REGISTRY).write_text("records: [edited]\n")
    spec = _stamp(monkeypatch, tmp_path, outcome, [REGISTRY])
    assert spec["verification_status"] == "NOT_ATTEMPTED"
    assert any(o.startswith("Replay outcome STALE:") for o in spec["known_obstacles"])


def test_a_receipt_without_a_source_digest_is_unverifiable(tmp_path, monkeypatch):
    _bound_repo(tmp_path)
    spec = _stamp(monkeypatch, tmp_path, _outcome(tmp_path, sources=False), [REGISTRY])
    assert spec["verification_status"] == "NOT_ATTEMPTED"
    assert any(o.startswith("Replay code binding UNVERIFIABLE:")
               for o in spec["known_obstacles"])


def test_a_changed_list_of_bound_sources_marks_the_receipt_stale(tmp_path, monkeypatch):
    _bound_repo(tmp_path)
    (tmp_path / "src/pkg/other.yaml").write_text("x: 1\n")
    spec = _stamp(monkeypatch, tmp_path, _outcome(tmp_path),
                  [REGISTRY, "src/pkg/other.yaml"])
    assert spec["verification_status"] == "NOT_ATTEMPTED"
    assert any(o.startswith("Replay outcome STALE:") for o in spec["known_obstacles"])


def test_activities_that_bind_nothing_are_unaffected(tmp_path, monkeypatch):
    _bound_repo(tmp_path)
    spec = _stamp(monkeypatch, tmp_path, _outcome(tmp_path, sources=False), None)
    assert spec["verification_status"] == "VERIFIED"


def test_removing_the_bound_source_declaration_marks_the_receipt_stale(tmp_path, monkeypatch):
    """Going from one bound file to none is a changed list too (#2203)."""
    _bound_repo(tmp_path)
    spec = _stamp(monkeypatch, tmp_path, _outcome(tmp_path), None)
    assert spec["verification_status"] == "NOT_ATTEMPTED"
    assert any(o.startswith("Replay outcome STALE:") for o in spec["known_obstacles"])


PIN = "a" * 64
ONE_KEY = ["wavelength_evidence.attributed_by"]


def _declared(keys: list[str], pin: str = PIN, reason: str = "x") -> list[dict]:
    return [{"entity": "ent:output", "keys": keys, "reason": reason, "recorded_sha256": pin}]


def _stamp_declarations(monkeypatch, root: Path, ran_under: list[dict] | None,
                        declared: list[dict] | None) -> dict:
    """Stamp a VERIFIED receipt written under ``ran_under`` against ``declared``.

    ``ran_under=None`` is a receipt written before the runner recorded declarations.
    """
    _bound_repo(root)
    outcome = _outcome(root, sources=False)
    if ran_under is not None:
        outcome["key_exclusions"] = replay_code.exclusion_declaration(ran_under)
    return _stamp(monkeypatch, root, outcome, None, declared)


@pytest.mark.parametrize("ran_under, declared", [
    (_declared(BOTH_KEYS), _declared(ONE_KEY)),  # narrowed (#2201)
    (_declared(ONE_KEY), _declared(BOTH_KEYS)),  # widened (#2218)
    (_declared(BOTH_KEYS), None),  # removed
    (None, _declared(BOTH_KEYS)),  # declared after the receipt was written (#2215)
    ([], _declared(BOTH_KEYS)),  # the same, from a runner that records declarations
    (_declared(BOTH_KEYS), _declared(BOTH_KEYS, pin="b" * 64)),  # re-pinned (#2202)
    (_declared(BOTH_KEYS), _declared(BOTH_KEYS) + _declared(ONE_KEY)),  # doubled (#2219)
], ids=["narrowed", "widened", "removed", "added-before-recording", "added",
        "re-pinned", "doubled"])
def test_any_change_to_the_declaration_marks_the_receipt_stale(
        tmp_path, monkeypatch, ran_under, declared):
    """One rule: the declaration a receipt ran under must be the declaration now.

    This replaces the per-output checks of the first review round, under which a receipt
    that left out nothing survived a narrower declaration (#2215).
    """
    spec = _stamp_declarations(monkeypatch, tmp_path, ran_under, declared)
    assert spec["verification_status"] == "NOT_ATTEMPTED"
    assert any(o.startswith("Replay outcome STALE:") for o in spec["known_obstacles"])


def test_the_same_declaration_keeps_the_receipt_verified(tmp_path, monkeypatch):
    """Key order and the reason text are not part of what the receipt ran under."""
    spec = _stamp_declarations(monkeypatch, tmp_path, _declared(BOTH_KEYS),
                               _declared(list(reversed(BOTH_KEYS)), reason="reworded"))
    assert spec["verification_status"] == "VERIFIED"


def test_a_refused_declaration_stamps_failed_with_its_message(tmp_path, monkeypatch):
    """A refusal is a failure of the declaration, not an unattempted replay (#2221)."""
    _bound_repo(tmp_path)
    declared = _declared(BOTH_KEYS, pin="abc")
    outcome = {**_outcome(tmp_path), "status": "ERROR",
               "message": "key_exclusions refused: ent:output pins no valid recorded_sha256",
               "key_exclusions": replay_code.exclusion_declaration(declared)}
    spec = _stamp(monkeypatch, tmp_path, outcome, [REGISTRY], declared)
    assert spec["verification_status"] == "FAILED"
    assert any(o.startswith("Replay ERROR: key_exclusions refused")
               for o in spec["known_obstacles"])


def test_a_source_digest_without_its_list_is_unverifiable(tmp_path, monkeypatch):
    """A receipt with a digest but no file list cannot skip the source check (#2224)."""
    _bound_repo(tmp_path)
    outcome = _outcome(tmp_path)
    del outcome["bound_source_files"]
    spec = _stamp(monkeypatch, tmp_path, outcome, None)
    assert spec["verification_status"] == "NOT_ATTEMPTED"
    assert any(o.startswith("Replay code binding UNVERIFIABLE:")
               for o in spec["known_obstacles"])


@pytest.mark.parametrize("paths", [["src/pkg/absent.yaml"], ["../outside.yaml"], []])
def test_an_unresolvable_source_list_has_no_digest(tmp_path, paths):
    _bound_repo(tmp_path)
    (tmp_path.parent / "outside.yaml").write_text("x: 1\n")
    assert replay_code.bound_sources_sha256(paths, tmp_path) is None


def test_the_source_digest_is_checkout_independent(tmp_path):
    digests = []
    for name in ("first", "second"):
        _bound_repo(tmp_path / name)
        digests.append(replay_code.bound_sources_sha256([REGISTRY], tmp_path / name))
    assert digests[0] is not None and digests[0] == digests[1]


def test_run_step_records_the_bound_source_digest(fake_repo):
    _bound_repo(fake_repo)
    entities = {"ent:sidecar": _record(fake_repo, "outputs/d/measurement_modality.yaml",
                                       RECORDED)}
    replay = {"expected_outputs": ["ent:sidecar"], "bound_source_files": [REGISTRY]}
    result = harness.run_step(
        _step(_write_command("outputs/d/measurement_modality.yaml", RECORDED)),
        entities, replay, timeout=30, dry_run=False)
    assert result.status == "VERIFIED", result
    assert result.bound_source_files == [REGISTRY]
    assert result.bound_sources_sha256 == replay_code.bound_sources_sha256([REGISTRY], fake_repo)


# --- the round-2 declarations --------------------------------------------------------


ADAPT = ("act:r2_adapt_growth", "act:r2_adapt_growth_t369", "act:r2_adapt_nd",
         "act:r2_adapt_redox", "act:r2_adapt_growth_samewell")
EXCLUDED = {"act:r2_adapt_nd": "ent:r2_nd_modality",
            "act:r2_adapt_growth_samewell": "ent:r2_samewell_modality"}


@pytest.fixture(scope="module")
def round2_manifest() -> dict:
    from microgrowagents.provenance import builder

    return dict(builder.build_all())["round2_manifest.yaml"]


@pytest.fixture(scope="module")
def round2_activities(round2_manifest) -> dict:
    return {a["activity_id"]: a for a in round2_manifest["activities"]}


def test_the_five_adapt_activities_bind_the_modality_registry(round2_activities):
    for activity_id in ADAPT:
        spec = round2_activities[activity_id]["replay"]
        assert spec["bound_source_files"] == [
            "src/microgrowagents/schema/measurement_modalities.yaml"], activity_id


def test_only_the_two_reworded_sidecars_declare_exclusions(round2_activities):
    for activity_id in ADAPT:
        spec = round2_activities[activity_id]["replay"]
        if activity_id not in EXCLUDED:
            assert "key_exclusions" not in spec, activity_id
            continue
        (exclusion,) = spec["key_exclusions"]
        assert exclusion["entity"] == EXCLUDED[activity_id]
        assert exclusion["entity"] in spec["expected_outputs"]
        assert exclusion["keys"] == BOTH_KEYS
        assert "#2198" in exclusion["reason"]
        assert spec["comparison_method"] == "BYTEWISE"


def test_each_exclusion_is_pinned_to_the_tracked_july_hash(round2_manifest, round2_activities):
    """The pin is read from the tracked replay-inputs contract, not from disk (#2202)."""
    contract = json.loads(
        (REPO_ROOT / "provenance/replay_inputs/matched_culture_pareto.json").read_text())
    pins = {record["original_path"]: record["original_sha256"]
            for record in contract["private_original_sidecars"]}
    paths = {entity["entity_id"]: entity.get("path") for entity in round2_manifest["entities"]}
    for activity_id, entity_id in EXCLUDED.items():
        (exclusion,) = round2_activities[activity_id]["replay"]["key_exclusions"]
        assert exclusion["recorded_sha256"] == pins[paths[entity_id]], activity_id


# --- the verifier ------------------------------------------------------------------


def _manifest_file(tmp_path: Path, replay: dict) -> Path:
    import yaml

    doc = {"entities": [{"entity_id": "ent:a", "path": "outputs/a.yaml"},
                        {"entity_id": "ent:b", "path": "outputs/b.yaml"},
                        {"entity_id": "ent:c"},
                        {"entity_id": "ent:t", "path": "outputs/t.tsv"}],
           "activities": [{"activity_id": "act:x", "generated": ["ent:a"],
                           "replay": {"command": "true", **replay}}]}
    path = tmp_path / "round9_manifest.yaml"
    path.write_text(yaml.safe_dump(doc))
    return path


def test_the_verifier_rejects_an_exclusion_outside_expected_outputs(tmp_path):
    path = _manifest_file(tmp_path, {"expected_outputs": ["ent:a"],
                                     "key_exclusions": _exclusion(entity="ent:b")})
    assert verifier.check_activity_references_across([path]) is False


def test_the_verifier_rejects_a_bound_source_that_does_not_exist(tmp_path, monkeypatch):
    monkeypatch.setattr(verifier, "REPO_ROOT", tmp_path)
    path = _manifest_file(tmp_path, {"expected_outputs": ["ent:a"],
                                     "bound_source_files": ["src/absent.yaml"]})
    assert verifier.check_activity_references_across([path]) is False


def test_the_verifier_rejects_an_exclusion_on_an_output_without_a_path(tmp_path):
    """A pathless output is never compared, so its exclusion would verify nothing (#2210)."""
    path = _manifest_file(tmp_path, {"expected_outputs": ["ent:a", "ent:c"],
                                     "key_exclusions": _exclusion(entity="ent:c")})
    assert verifier.check_activity_references_across([path]) is False


@pytest.mark.parametrize("pin", [None, "abc", "A" * 64])
def test_the_verifier_rejects_an_exclusion_without_a_valid_pin(tmp_path, pin):
    (exclusion,) = _exclusion(entity="ent:a")
    exclusion["recorded_sha256"] = pin
    path = _manifest_file(tmp_path, {"expected_outputs": ["ent:a"],
                                     "key_exclusions": [exclusion]})
    assert verifier.check_activity_references_across([path]) is False


def test_the_verifier_rejects_a_bound_source_that_links_outside_the_checkout(
        tmp_path, monkeypatch):
    """The verifier and the digest must agree about what resolves (#2211)."""
    root = tmp_path / "repo"
    (root / "src").mkdir(parents=True)
    (tmp_path / "outside.yaml").write_text("x: 1\n")
    (root / "src/link.yaml").symlink_to(tmp_path / "outside.yaml")
    monkeypatch.setattr(verifier, "REPO_ROOT", root)
    path = _manifest_file(tmp_path, {"expected_outputs": ["ent:a"],
                                     "bound_source_files": ["src/link.yaml"]})
    assert verifier.check_activity_references_across([path]) is False


def test_the_verifier_accepts_well_formed_declarations(tmp_path, monkeypatch):
    monkeypatch.setattr(verifier, "REPO_ROOT", tmp_path)
    (tmp_path / "src").mkdir()
    (tmp_path / "src/registry.yaml").write_text("x: 1\n")
    path = _manifest_file(tmp_path, {"expected_outputs": ["ent:a"],
                                     "key_exclusions": _exclusion(entity="ent:a"),
                                     "bound_source_files": ["src/registry.yaml"]})
    assert verifier.check_activity_references_across([path]) is True


@pytest.mark.parametrize("change", [
    {"keys": [""]},
    {"keys": ["wavelength_evidence..basis"]},
], ids=["empty-key", "empty-part"])
def test_the_verifier_rejects_a_key_the_runner_would_refuse(tmp_path, change):
    """The verifier and the runner share one validator (#2223)."""
    (exclusion,) = _exclusion(entity="ent:a")
    path = _manifest_file(tmp_path, {"expected_outputs": ["ent:a"],
                                     "key_exclusions": [{**exclusion, **change}]})
    assert verifier.check_activity_references_across([path]) is False


def test_the_verifier_rejects_an_output_declared_twice(tmp_path):
    path = _manifest_file(tmp_path, {"expected_outputs": ["ent:a"],
                                     "key_exclusions": _exclusion(entity="ent:a") * 2})
    assert verifier.check_activity_references_across([path]) is False


def test_the_verifier_rejects_an_exclusion_on_a_table(tmp_path):
    path = _manifest_file(tmp_path, {"expected_outputs": ["ent:t"],
                                     "key_exclusions": _exclusion(entity="ent:t")})
    assert verifier.check_activity_references_across([path]) is False


def test_the_verifier_reads_each_manifests_own_entity_paths(tmp_path):
    """As the runner does, so the answer cannot depend on the order of manifests (#2223)."""
    import yaml

    with_path = tmp_path / "round8_manifest.yaml"
    with_path.write_text(yaml.safe_dump(
        {"entities": [{"entity_id": "ent:x", "path": "outputs/x.yaml"}], "activities": []}))
    without = tmp_path / "round9_manifest.yaml"
    without.write_text(yaml.safe_dump(
        {"entities": [{"entity_id": "ent:x"}],
         "activities": [{"activity_id": "act:x", "generated": ["ent:x"],
                         "replay": {"command": "true", "expected_outputs": ["ent:x"],
                                    "key_exclusions": _exclusion(entity="ent:x")}}]}))
    assert verifier.check_activity_references_across([with_path, without]) is False
    assert verifier.check_activity_references_across([without, with_path]) is False


def test_the_schema_and_the_validator_share_one_key_pattern():
    import yaml

    schema = yaml.safe_load(
        (REPO_ROOT / "src/microgrowagents/schema/provenance_manifest.yaml").read_text())
    keys = schema["classes"]["KeyExclusion"]["attributes"]["keys"]
    assert keys["pattern"] == replay_code.KEY_PATH_PATTERN
