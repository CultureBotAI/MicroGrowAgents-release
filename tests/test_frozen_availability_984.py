"""Private frozen originals keep separate, verifiable public views (#984, #1072)."""

import hashlib
import json
from pathlib import Path

import pytest

from microgrowagents.utils.checksums import compute_paths_checksums
from microgrowagents.utils.curated_inputs import expected_members
from microgrowagents.utils.distribution_availability import load_frozen_availability
from scripts import hash_input_data as inputs
from scripts import verify_frozen_baseline as frozen
from tests.release_tree import stripped_count


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fixture(root: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, Path]:
    original = root / "data/experimental/round2_validation/private.bin"
    original.parent.mkdir(parents=True)
    original.write_bytes(b"pinned private original")
    manifest = compute_paths_checksums([original.relative_to(root).as_posix()], root=root)
    manifest_path = root / "round2_primary_data_manifest.json"
    manifest_path.write_text(json.dumps(manifest))
    baseline = root / "frozen_baseline.json"
    baseline.write_text(json.dumps({"entities": {"ent:private": {
        "path": original.relative_to(root).as_posix(), "sha256": _sha(original.read_bytes()),
    }}}))
    derivative = root / "data/redacted/frozen/view.bin"
    derivative.parent.mkdir(parents=True)
    derivative.write_bytes(b"public scientific view")
    record = derivative.with_name("derivation.json")
    record.write_bytes(b'{"redacted_keys": ["metadata.author"]}')
    policy = root / "provenance/frozen_distribution/availability.json"
    policy.parent.mkdir(parents=True)
    policy.write_text(json.dumps({"schema_version": 1, "files": {
        original.relative_to(root).as_posix(): {
            "sha256": _sha(original.read_bytes()), "status": "withheld", "reason": "Privacy.",
            "derivative": {"path": derivative.relative_to(root).as_posix(),
                           "sha256": _sha(derivative.read_bytes()),
                           "record_path": record.relative_to(root).as_posix(),
                           "record_sha256": _sha(record.read_bytes())},
        },
    }}))
    curated = root / "provenance/input_availability.json"
    curated.write_text(json.dumps({"schema_version": 1, "files": {}}))
    monkeypatch.setattr(inputs, "ROOT", root)
    monkeypatch.setattr(frozen, "REPO_ROOT", root)
    monkeypatch.setattr(frozen, "BASELINE", baseline)
    monkeypatch.setattr(frozen, "AVAILABILITY", curated)
    original.unlink()
    return manifest_path, derivative, record


def test_round2_integrity_accepts_approved_view_without_claiming_original_fingerprint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    manifest, _, _ = _fixture(tmp_path, monkeypatch)
    assert inputs.cmd_verify(manifest, "round2-primary") == 0
    output = capsys.readouterr().out
    assert "WITHHELD" in output
    assert "redacted derivative available" in output
    assert "not checkable" in output


def test_frozen_default_reports_missing_view_without_breaking_data_less_gates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    _, derivative, record = _fixture(tmp_path, monkeypatch)
    derivative.unlink()
    record.unlink()
    assert frozen.main([]) == 0
    output = capsys.readouterr().out
    assert "0 missing · 1 unavailable/withheld" in output
    assert "redacted derivative missing" in output


@pytest.mark.parametrize("change", ["original", "derivative", "record", "missing_derivative",
                                  "missing_record", "wrong_original_pin", "no_derivative"])
def test_round2_integrity_refuses_changed_or_incomplete_private_view(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str,
) -> None:
    manifest, derivative, record = _fixture(tmp_path, monkeypatch)
    if change == "original":
        (tmp_path / "data/experimental/round2_validation/private.bin").write_bytes(b"drift")
    elif change in {"derivative", "record"}:
        (derivative if change == "derivative" else record).write_bytes(b"drift")
    elif change.startswith("missing"):
        (derivative if change == "missing_derivative" else record).unlink()
    else:
        path = tmp_path / "provenance/frozen_distribution/availability.json"
        policy = json.loads(path.read_text())
        entry = next(iter(policy["files"].values()))
        if change == "wrong_original_pin":
            entry["sha256"] = "0" * 64
        else:
            del entry["derivative"]
        path.write_text(json.dumps(policy))
    assert inputs.cmd_verify(manifest, "round2-primary") == 1


def test_conflicting_policy_ownership_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    _fixture(tmp_path, monkeypatch)
    source = tmp_path / "provenance/frozen_distribution/availability.json"
    (tmp_path / "provenance/input_availability.json").write_bytes(source.read_bytes())
    assert frozen.main([]) == 1
    assert "Duplicate" in capsys.readouterr().out


def test_present_original_drift_is_not_excused_by_a_valid_view(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fixture(tmp_path, monkeypatch)
    (tmp_path / "data/experimental/round2_validation/private.bin").write_bytes(b"drift")
    assert frozen.main([]) == 1


def test_round2_uses_only_policy_paths_in_its_authoritative_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    manifest, _, _ = _fixture(tmp_path, monkeypatch)
    baseline = tmp_path / "frozen_baseline.json"
    frozen_records = json.loads(baseline.read_text())
    unrelated = "outputs/analysis/private.md"
    frozen_records["entities"]["ent:unrelated"] = {"path": unrelated, "sha256": "a" * 64}
    baseline.write_text(json.dumps(frozen_records))
    policy = tmp_path / "provenance/frozen_distribution/availability.json"
    data = json.loads(policy.read_text())
    data["files"][unrelated] = {"sha256": "a" * 64, "status": "withheld", "reason": "Privacy.",
        "derivative": {"path": "data/redacted/frozen/absent.md", "sha256": "b" * 64,
                       "record_path": "data/redacted/frozen/absent.json", "record_sha256": "c" * 64}}
    policy.write_text(json.dumps(data))
    assert inputs.cmd_verify(manifest, "round2-primary") == 0
    assert unrelated not in capsys.readouterr().out


@pytest.mark.parametrize("kind", ["unknown_original", "protected_path", "conflicting_record"])
def test_invalid_frozen_policy_does_not_grant_an_exception(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str,
) -> None:
    _fixture(tmp_path, monkeypatch)
    policy = tmp_path / "provenance/frozen_distribution/availability.json"
    data = json.loads(policy.read_text())
    name, entry = next(iter(data["files"].items()))
    if kind == "unknown_original":
        data["files"]["unrecorded"] = data["files"].pop(name)
    elif kind == "protected_path":
        entry["derivative"]["path"] = name
    else:
        entry["derivative"]["record_path"] = entry["derivative"]["path"]
    policy.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        load_frozen_availability(tmp_path)


def test_separate_policy_preserves_the_published_curated_contract() -> None:
    root = Path(__file__).resolve().parents[1]
    public = expected_members(root)
    frozen_policy = load_frozen_availability(root)
    assert len(public) == 20
    # The public clean tree ships the policy without its entry for the artifact index (#1759).
    removed = stripped_count("provenance/frozen_distribution/availability.json", root)
    assert removed in (0, 1)
    assert len(frozen_policy) == 3 - removed
    assert not public.keys() & frozen_policy.keys()
    assert all(entry["derivative"]["path"] not in public for entry in frozen_policy.values())
