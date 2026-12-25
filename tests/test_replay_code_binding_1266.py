"""Portable and conservative replay code bindings (#1266, #1385–#1388, #1390).

Real minimal files exercise relocation and missing-source evidence without running
scientific producers or changing historical replay sidecars.
"""
from __future__ import annotations

import copy
import hashlib
import sys
from pathlib import Path

import pytest

from microgrowagents.provenance.builder import assembly

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import run_provenance_replay as harness  # noqa: E402


def write_script(root: Path, relative: str = "scripts/produce.py", content: bytes = b"pass\n") -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def manifest(command: str) -> dict:
    return {
        "entities": [{"entity_id": "ent:output", "path": "outputs/result.txt"}],
        "activities": [{"activity_id": "act:test", "replay": {
            "command": command, "verification_status": "NOT_ATTEMPTED",
            "expected_outputs": ["ent:output"],
        }}],
    }


def stamp(monkeypatch: pytest.MonkeyPatch, root: Path, command: str, outcome: dict) -> dict:
    monkeypatch.setattr(assembly, "REPO_ROOT", root)
    monkeypatch.setattr(assembly, "_REPLAY", {"act:test": outcome})
    record = manifest(command)
    assembly.stamp_replay_outcomes(record)
    return record["activities"][0]["replay"]


@pytest.mark.parametrize("command,relative", [
    ("uv run python scripts/produce.py", "scripts/produce.py"),
    ("cd analysis && uv run python produce.py", "analysis/produce.py"),
    ("just produce", "scripts/produce.py"),
])
def test_digest_is_checkout_independent(tmp_path, monkeypatch, command, relative):
    roots = [tmp_path / "first", tmp_path / "second"]
    digests = []
    for root in roots:
        write_script(root, relative)
        (root / "justfile").write_text("produce:\n    uv run python scripts/produce.py\n")
        digest = harness.command_code_sha256(command, root)
        assert digest is not None
        monkeypatch.setattr(assembly, "REPO_ROOT", root)
        assert assembly._command_code_sha256(command) == digest
        digests.append(digest)
    assert digests[0] == digests[1]


@pytest.mark.parametrize("recorded", [None, "a" * 64])
def test_missing_current_script_cannot_verify(tmp_path, monkeypatch, recorded):
    """A matching command and old VERIFIED label cannot bind absent script bytes."""
    command = "uv run python scripts/absent.py"
    outcome = {"command": command, "status": "VERIFIED", "code_sha256": recorded}
    before = copy.deepcopy(outcome)
    spec = stamp(monkeypatch, tmp_path, command, outcome)
    assert spec["verification_status"] == "NOT_ATTEMPTED"
    assert outcome == before


def test_legacy_record_relocates_only_from_recorded_output_path(tmp_path, monkeypatch):
    root = tmp_path / "new-checkout"
    script = write_script(root)
    historical = "/retained/original-checkout"
    digest = hashlib.sha256()
    digest.update(f"{historical}/scripts/produce.py".encode())
    digest.update(script.read_bytes())
    command = "uv run python scripts/produce.py"
    outcome = {"command": command, "status": "VERIFIED", "code_sha256": digest.hexdigest(),
               "outputs": [{"entity_id": "ent:output", "path": f"{historical}/outputs/result.txt"}]}
    before = copy.deepcopy(outcome)
    spec = stamp(monkeypatch, root, command, outcome)
    assert spec["verification_status"] == "VERIFIED"
    assert outcome == before


SCHEME = "repo-relative-scripts-v2"


def portable_outcome(root: Path, command: str, status: str = "VERIFIED") -> dict:
    return {"command": command, "status": status, "code_hash_scheme": SCHEME,
            "code_sha256": harness.command_code_sha256(command, root)}


def test_portable_stamp_relocates_then_detects_source_change(tmp_path, monkeypatch):
    first, second = tmp_path / "first", tmp_path / "second"
    write_script(first)
    script = write_script(second)
    command = "uv run python scripts/produce.py"
    outcome = portable_outcome(first, command)
    assert stamp(monkeypatch, second, command, outcome)["verification_status"] == "VERIFIED"
    script.write_bytes(b"print('changed')\n")
    spec = stamp(monkeypatch, second, command, outcome)
    assert spec["verification_status"] == "NOT_ATTEMPTED"
    assert spec["known_obstacles"][0].startswith("Replay outcome STALE:")


def test_script_name_is_bound_even_when_contents_match(tmp_path):
    write_script(tmp_path, "scripts/first.py")
    write_script(tmp_path, "scripts/second.py")
    assert harness.command_code_sha256("python scripts/first.py", tmp_path) != (
        harness.command_code_sha256("python scripts/second.py", tmp_path))


@pytest.mark.parametrize("kind", ["parent", "external_symlink", "missing_companion"])
def test_uncontained_or_partially_missing_scripts_have_no_digest(tmp_path, kind):
    root = tmp_path / "repo"
    write_script(root)
    if kind == "parent":
        write_script(tmp_path, "external.py")
        command = "python ../external.py"
    elif kind == "external_symlink":
        external = write_script(tmp_path, "external.py")
        (root / "scripts/link.py").symlink_to(external)
        command = "python scripts/link.py"
    else:
        command = "python scripts/produce.py && python scripts/missing.py"
    assert harness.command_code_sha256(command, root) is None


@pytest.mark.parametrize("scheme", ["unknown-v8", "", None])
def test_unknown_or_explicit_null_scheme_cannot_verify(tmp_path, monkeypatch, scheme):
    write_script(tmp_path)
    command = "python scripts/produce.py"
    outcome = portable_outcome(tmp_path, command)
    outcome["code_hash_scheme"] = scheme
    spec = stamp(monkeypatch, tmp_path, command, outcome)
    assert spec["verification_status"] == "NOT_ATTEMPTED"
    assert spec["known_obstacles"][0].startswith("Replay code binding UNVERIFIABLE:")


@pytest.mark.parametrize("outputs", [
    [],
    [{"entity_id": "ent:output", "path": "outputs/result.txt"}],
    [{"entity_id": "ent:output", "path": "/old/different/result.txt"}],
    [{"entity_id": "ent:output", "path": "/old/outputs/result.txt"},
     {"entity_id": "ent:output", "path": "/other/outputs/result.txt"}],
    [{"entity_id": "ent:unknown", "path": "/old/outputs/result.txt"}],
])
def test_insufficient_legacy_evidence_is_location_independent(tmp_path, monkeypatch, outputs):
    """Do not turn relocation or unrecorded path guesses into source-change claims."""
    command = "python scripts/produce.py"
    outcome = {"command": command, "status": "VERIFIED", "code_sha256": "a" * 64,
               "outputs": outputs}
    specs = []
    for name in ("first", "second"):
        root = tmp_path / name
        write_script(root)
        specs.append(stamp(monkeypatch, root, command, outcome))
    assert specs[0] == specs[1]
    assert specs[0]["verification_status"] == "NOT_ATTEMPTED"
    assert specs[0]["known_obstacles"][0].startswith("Replay code binding UNVERIFIABLE:")


def test_legacy_byte_change_still_invalidates(tmp_path, monkeypatch):
    root = tmp_path / "new"
    write_script(root, content=b"changed\n")
    command = "python scripts/produce.py"
    digest = hashlib.sha256(b"/old/scripts/produce.py" + b"pass\n").hexdigest()
    outcome = {"command": command, "status": "VERIFIED", "code_sha256": digest,
               "outputs": [{"entity_id": "ent:output", "path": "/old/outputs/result.txt"}]}
    spec = stamp(monkeypatch, root, command, outcome)
    assert spec["verification_status"] == "NOT_ATTEMPTED"
    assert spec["known_obstacles"][0].startswith("Replay outcome STALE:")


@pytest.mark.parametrize("status,expected", [("FAILED", "FAILED"), ("ERROR", "FAILED"),
                                           ("SKIPPED", "NOT_ATTEMPTED")])
def test_current_binding_never_upgrades_failed_or_skipped_result(tmp_path, monkeypatch, status, expected):
    write_script(tmp_path)
    command = "python scripts/produce.py"
    outcome = portable_outcome(tmp_path, command, status)
    assert stamp(monkeypatch, tmp_path, command, outcome)["verification_status"] == expected


def test_changed_command_cannot_reuse_matching_script_digest(tmp_path, monkeypatch):
    write_script(tmp_path)
    outcome = portable_outcome(tmp_path, "python scripts/produce.py --before")
    spec = stamp(monkeypatch, tmp_path, "python scripts/produce.py --after", outcome)
    assert spec["verification_status"] == "NOT_ATTEMPTED"


def test_new_step_results_declare_the_portable_scheme():
    from dataclasses import asdict

    result = harness.StepResult("act:test", "label", "command", "BYTEWISE", "SKIPPED")
    assert asdict(result)["code_hash_scheme"] == SCHEME


def test_unverifiable_live_binding_does_not_change_scientific_golden():
    from tests.test_provenance_builder_modules import _digest

    baseline = manifest("python missing.py")
    live = copy.deepcopy(baseline)
    live["activities"][0]["replay"]["known_obstacles"] = [
        "Replay code binding UNVERIFIABLE: legacy evidence missing."]
    assert _digest(live) == _digest(baseline)
    live["activities"][0]["replay"]["known_obstacles"].append("Historical source unknown")
    assert _digest(live) != _digest(baseline)


@pytest.mark.parametrize("dry_run", [False, True])
def test_runner_serializes_new_scheme_and_preserves_other_records(tmp_path, monkeypatch, dry_run):
    """The real CLI boundary writes new synthetic stamps and keeps carried records."""
    import json
    import shlex

    import yaml

    root = tmp_path / "repo"
    write_script(root, content=(b"from pathlib import Path\n"
                               b"Path('outputs/result.txt').write_text('retained bytes\\n')\n"))
    (root / "outputs").mkdir()
    output = root / "outputs/result.txt"
    output.write_text("retained bytes\n")
    command = f"{shlex.quote(sys.executable)} scripts/produce.py"
    record = manifest(command)
    record["entities"][0]["sha256"] = hashlib.sha256(output.read_bytes()).hexdigest()
    activity = record["activities"][0]
    activity.update({"determinism": "DETERMINISTIC", "generated": ["ent:output"]})
    activity["replay"].update({"environment_ref": "env:test", "comparison_method": "BYTEWISE"})
    manifest_path = root / "manifest.yaml"
    manifest_path.write_text(yaml.safe_dump(record))
    sidecar = root / "replay_results.json"
    retained = {"act:historical": {"command": "retained command", "status": "FAILED",
                                   "code_sha256": "b" * 64}}
    sidecar.write_text(json.dumps(retained))
    before = sidecar.read_bytes()
    monkeypatch.setattr(harness, "REPO_ROOT", root)
    monkeypatch.setattr(harness, "BACKUP_ROOT", tmp_path / "backups")
    monkeypatch.setattr(sys, "argv", ["replay", "--manifests", str(manifest_path),
                                    "--output", str(sidecar)] + (["--dry-run"] if dry_run else []))
    assert harness.main() == 0
    assert output.read_text() == "retained bytes\n"
    if dry_run:
        assert sidecar.read_bytes() == before
    else:
        written = json.loads(sidecar.read_text())
        assert written["act:historical"] == retained["act:historical"]
        outcome = written["act:test"]
        assert outcome["code_hash_scheme"] == SCHEME
        assert outcome["status"] == "VERIFIED"
        assert outcome["code_sha256"] == harness.command_code_sha256(command, root)
        assert stamp(monkeypatch, root, command, outcome)["verification_status"] == "VERIFIED"


def test_explicit_cd_does_not_bind_a_different_root_script(tmp_path, monkeypatch):
    """A same-named root file cannot replace the command's missing working-dir file."""
    write_script(tmp_path, "produce.py")
    (tmp_path / "analysis").mkdir()
    command = "cd analysis && python produce.py"
    assert harness.command_code_sha256(command, tmp_path) is None
    monkeypatch.setattr(assembly, "REPO_ROOT", tmp_path)
    assert assembly._command_code_sha256(command) is None


def test_missing_cd_directory_cannot_fall_back_to_root(tmp_path):
    write_script(tmp_path, "produce.py")
    assert harness.command_code_sha256("cd absent && python produce.py", tmp_path) is None


def test_cd_hash_ignores_unexecuted_same_named_root_file(tmp_path):
    root_script = write_script(tmp_path, "produce.py")
    write_script(tmp_path, "analysis/produce.py")
    command = "cd analysis && python produce.py"
    before = harness.command_code_sha256(command, tmp_path)
    assert before is not None
    root_script.write_bytes(b"this file is not the command target\n")
    assert harness.command_code_sha256(command, tmp_path) == before


def test_legacy_cd_candidates_require_a_resolvable_current_target(tmp_path, monkeypatch):
    root = tmp_path / "new"
    root_script = write_script(root, "produce.py")
    target = write_script(root, "analysis/produce.py")
    digest = hashlib.sha256()
    for relative in ("analysis/produce.py", "produce.py"):
        digest.update(f"/old/{relative}".encode())
        digest.update((root / relative).read_bytes())
    command = "cd analysis && python produce.py"
    outcome = {"command": command, "status": "VERIFIED", "code_sha256": digest.hexdigest(),
               "outputs": [{"entity_id": "ent:output", "path": "/old/outputs/result.txt"}]}
    assert stamp(monkeypatch, root, command, outcome)["verification_status"] == "VERIFIED"
    target.unlink()
    assert root_script.is_file()
    spec = stamp(monkeypatch, root, command, outcome)
    assert spec["verification_status"] == "NOT_ATTEMPTED"
    assert spec["known_obstacles"][0].startswith("Replay code binding UNVERIFIABLE:")


def test_legacy_digest_must_cover_the_actual_sequential_cd_target(tmp_path, monkeypatch):
    """Legacy root fallbacks cannot certify an executed file omitted from its digest."""
    root = tmp_path / "repo"
    root_script = write_script(root, "produce.py")
    actual = write_script(root, "a/b/produce.py", b"actual target\n")
    command = "cd a && cd b && python produce.py"
    digest = hashlib.sha256(b"/old/produce.py" + root_script.read_bytes()).hexdigest()
    outcome = {"command": command, "status": "VERIFIED", "code_sha256": digest,
               "outputs": [{"entity_id": "ent:output", "path": "/old/outputs/result.txt"}]}
    assert harness.command_code_sha256(command, root) is not None
    spec = stamp(monkeypatch, root, command, outcome)
    assert spec["verification_status"] == "NOT_ATTEMPTED"
    assert spec["known_obstacles"][0].startswith("Replay code binding UNVERIFIABLE:")
    actual.write_bytes(b"changed actual target\n")
    assert stamp(monkeypatch, root, command, outcome)["verification_status"] == "NOT_ATTEMPTED"


@pytest.mark.parametrize("body", [
    "cd analysis && python produce.py",
    "if true; then python produce.py; fi",
    "for source in produce.py; do python $source; done",
])
def test_recipe_working_directory_or_control_flow_is_not_guessed(tmp_path, body):
    write_script(tmp_path, "produce.py")
    (tmp_path / "analysis").mkdir()
    (tmp_path / "justfile").write_text(f"produce:\n    {body}\n")
    assert harness.command_code_sha256("just produce", tmp_path) is None


def test_legacy_recipe_retains_its_original_candidate_set(tmp_path, monkeypatch):
    """Portable discovery must not be retroactively substituted in old digests."""
    root = tmp_path / "new"
    write_script(root, "scripts/produce.py")
    write_script(root, "scripts/mentioned.py", b"historically included comment token\n")
    (root / "justfile").write_text(
        "produce:\n    # source note scripts/mentioned.py\n    python scripts/produce.py\n")
    digest = hashlib.sha256()
    for relative in ("scripts/mentioned.py", "scripts/produce.py"):
        digest.update(f"/old/{relative}".encode())
        digest.update((root / relative).read_bytes())
    command = "just produce"
    outcome = {"command": command, "status": "VERIFIED", "code_sha256": digest.hexdigest(),
               "outputs": [{"entity_id": "ent:output", "path": "/old/outputs/result.txt"}]}
    assert stamp(monkeypatch, root, command, outcome)["verification_status"] == "VERIFIED"


@pytest.mark.parametrize("modifier", ["@", "-", "@-", "-@"])
def test_native_recipe_modifiers_cannot_hide_a_directory_change(tmp_path, modifier):
    """Quiet and ignore-error lines must not bind the wrong root-level script."""
    write_script(tmp_path, "produce.py", b"unexecuted root script\n")
    write_script(tmp_path, "analysis/produce.py", b"actual recipe target\n")
    (tmp_path / "justfile").write_text(
        f"produce:\n    {modifier}cd analysis && python produce.py\n")
    assert harness.command_code_sha256("just produce", tmp_path) is None


@pytest.mark.parametrize("modifier", ["@", "-", "@-", "-@"])
def test_native_recipe_modifiers_preserve_simple_script_binding(tmp_path, modifier):
    actual = write_script(tmp_path, "scripts/produce.py")
    (tmp_path / "justfile").write_text(
        f"produce:\n    {modifier}python scripts/produce.py\n")
    digest = harness.command_code_sha256("just produce", tmp_path)
    assert digest is not None
    actual.write_bytes(b"changed recognized script\n")
    assert harness.command_code_sha256("just produce", tmp_path) != digest


@pytest.mark.parametrize("command", [
    "echo cd analysis && python produce.py",
    "python produce.py --label cd analysis",
])
def test_cd_argument_cannot_redirect_script_binding(tmp_path, command):
    """Ambiguous argument tokens cannot change the script's execution directory."""
    actual = write_script(tmp_path, "produce.py", b"actual root target\n")
    write_script(tmp_path, "analysis/produce.py", b"different target\n")
    assert harness.command_code_sha256(command, tmp_path) is None
    actual.write_bytes(b"changed actual target\n")
    assert harness.command_code_sha256(command, tmp_path) is None
