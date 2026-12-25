"""Fail-closed identity and verifier-result checks for the retained publisher audit."""

import base64
import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from scripts.adhoc.verify_publisher_attestations_20261019 import (
    PUBLISHER_DOCUMENTS,
    prepare_trial,
    publisher_repository,
    run_verifier,
    select_inventory,
    verification_command,
    write_new_report,
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fixture_trial(tmp_path: Path) -> tuple[dict, Path]:
    """Use real retained bytes and a minimal unsigned statement for identity checks."""
    wheel = tmp_path / "demo-1-py3-none-any.whl"
    wheel.write_bytes(b"wheel bytes are never executed")
    statement = {"subject": [{"name": wheel.name, "digest": {"sha256": digest(wheel.read_bytes())}}]}
    provenance = {
        "attestation_bundles": [{
            "publisher": {"kind": "GitHub", "repository": "owner/project"},
            "attestations": [{"envelope": {
                "statement": base64.b64encode(json.dumps(statement).encode()).decode(),
                "signature": "unsigned test fixture",
            }}],
        }],
    }
    attestation = tmp_path / "provenance.json"
    attestation.write_text(json.dumps(provenance))
    trial = {
        "filename": wheel.name,
        "sha256": digest(wheel.read_bytes()),
        "publisher_provenance": {
            "path": attestation.name,
            "sha256": digest(attestation.read_bytes()),
            "status": "retrieved; signature not independently verified",
        },
    }
    return trial, attestation


def test_preflight_binds_to_independent_repository_and_retained_bytes(tmp_path):
    trial, _ = fixture_trial(tmp_path)
    row = prepare_trial(tmp_path, tmp_path, "demo", trial, "https://github.com/owner/project")
    assert row["status"] == "ready_for_verification"
    assert row["signature_independently_verified"] is False
    assert row["expected_repository"] == "https://github.com/owner/project"
    command = verification_command(row)
    assert "pypi-attestations==0.0.30" in command
    assert command[command.index("--repository") + 1] == row["expected_repository"]
    assert command[command.index("--provenance-file") + 1] == str(tmp_path / "provenance.json")


def test_repository_claim_cannot_define_its_own_trust(tmp_path):
    trial, _ = fixture_trial(tmp_path)
    with pytest.raises(ValueError, match="publisher repository"):
        prepare_trial(tmp_path, tmp_path, "demo", trial, "https://github.com/another/project")


def test_separate_publisher_requires_reviewed_document_evidence():
    source = "https://github.com/matplotlib/matplotlib"
    assert publisher_repository("matplotlib", source, None) == source
    with pytest.raises(ValueError, match="publisher identity"):
        publisher_repository("matplotlib", source, {"documents": []})


def test_publisher_mapping_is_explicit_pinned_and_package_specific(monkeypatch):
    texts = ["official [Matplotlib releases", "matplotlib/matplotlib-release"]
    hashes = tuple(digest(text.encode()) for text in texts)
    monkeypatch.setattr(
        "scripts.adhoc.verify_publisher_attestations_20261019.PUBLISHER_DOCUMENT_HASHES", hashes,
    )
    evidence = {"documents": [
        {"url": url, "text": text, "sha256": expected}
        for url, text, expected in zip(PUBLISHER_DOCUMENTS, texts, hashes, strict=True)
    ]}
    source = "https://github.com/matplotlib/matplotlib"
    assert publisher_repository("matplotlib", source, evidence) == (
        "https://github.com/matplotlib/matplotlib-release"
    )
    assert publisher_repository("other", source, evidence) == source
    evidence["documents"][0]["text"] += " altered"
    evidence["documents"][0]["sha256"] = digest(evidence["documents"][0]["text"].encode())
    with pytest.raises(ValueError, match="sha256"):
        publisher_repository("matplotlib", source, evidence)


@pytest.mark.parametrize("target", ["wheel", "provenance"])
def test_changed_retained_bytes_refused(tmp_path, target):
    trial, attestation = fixture_trial(tmp_path)
    path = tmp_path / trial["filename"] if target == "wheel" else attestation
    path.write_bytes(path.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="sha256"):
        prepare_trial(tmp_path, tmp_path, "demo", trial, "https://github.com/owner/project")


@pytest.mark.parametrize("change", ["name", "digest", "empty_bundles", "empty_attestations"])
def test_wrong_or_empty_statement_refused_even_when_provenance_hash_matches(tmp_path, change):
    trial, attestation = fixture_trial(tmp_path)
    provenance = json.loads(attestation.read_text())
    if change == "empty_bundles":
        provenance["attestation_bundles"] = []
    elif change == "empty_attestations":
        provenance["attestation_bundles"][0]["attestations"] = []
    else:
        envelope = provenance["attestation_bundles"][0]["attestations"][0]["envelope"]
        statement = json.loads(base64.b64decode(envelope["statement"]))
        if change == "name":
            statement["subject"][0]["name"] = "other.whl"
        else:
            statement["subject"][0]["digest"]["sha256"] = "0" * 64
        envelope["statement"] = base64.b64encode(json.dumps(statement).encode()).decode()
    attestation.write_text(json.dumps(provenance))
    trial["publisher_provenance"]["sha256"] = digest(attestation.read_bytes())
    with pytest.raises(ValueError, match="subject|empty"):
        prepare_trial(tmp_path, tmp_path, "demo", trial, "https://github.com/owner/project")


def test_absent_publisher_provenance_is_unavailable_not_verified(tmp_path):
    trial, _ = fixture_trial(tmp_path)
    trial["publisher_provenance"] = {"status": "not published (HTTP 404)"}
    row = prepare_trial(tmp_path, tmp_path, "demo", trial, "https://github.com/owner/project")
    assert row["status"] == "unavailable"
    assert row["signature_independently_verified"] is False


@pytest.mark.parametrize("exit_code", [0, 1, 2])
def test_verifier_status_requires_success_and_captures_evidence(tmp_path, monkeypatch, exit_code):
    trial, _ = fixture_trial(tmp_path)
    row = prepare_trial(tmp_path, tmp_path, "demo", trial, "https://github.com/owner/project")
    calls = []

    def external_verifier(command, **kwargs):
        calls.append(command)
        assert kwargs["env"]["XDG_CACHE_HOME"] == str(tmp_path / "cache" / "xdg-cache")
        assert kwargs["env"]["XDG_DATA_HOME"] == str(tmp_path / "cache" / "xdg-data")
        return subprocess.CompletedProcess(command, exit_code, "verification output", "diagnostic")

    monkeypatch.setattr(subprocess, "run", external_verifier)
    result = run_verifier(row, tmp_path / "cache")
    assert len(calls) == 1
    assert result["signature_independently_verified"] is (exit_code == 0)
    assert result["status"] == ("verified" if exit_code == 0 else "verification_failed")
    assert result["exit_code"] == exit_code
    assert result["stdout"] == "verification output"
    assert result["stderr"] == "diagnostic"


def test_verifier_rechecks_inputs_before_process(tmp_path, monkeypatch):
    trial, attestation = fixture_trial(tmp_path)
    row = prepare_trial(tmp_path, tmp_path, "demo", trial, "https://github.com/owner/project")
    attestation.write_bytes(b"changed after preflight")

    def forbidden(*args, **kwargs):
        pytest.fail("Changed inputs must not reach the verifier")

    monkeypatch.setattr(subprocess, "run", forbidden)
    with pytest.raises(ValueError, match="sha256"):
        run_verifier(row, tmp_path / "cache")


def test_report_refuses_existing_file_and_dangling_symlink(tmp_path):
    output = tmp_path / "result.json"
    output.write_text("original")
    with pytest.raises(FileExistsError):
        write_new_report(output, {"status": "new"})
    assert output.read_text() == "original"
    output.unlink()
    output.symlink_to(tmp_path / "absent.json")
    with pytest.raises(FileExistsError):
        write_new_report(output, {"status": "new"})
    assert not (tmp_path / "absent.json").exists()


@pytest.mark.parametrize("case", ["scope_empty", "inventory_empty", "scope_duplicate", "inventory_duplicate", "unknown", "missing_scope_entry"])
def test_incomplete_or_ambiguous_inventory_refused(case):
    scope = {"packages": [{"name": "demo", "repository": "https://github.com/owner/demo"}]}
    inventory = [{"name": "demo"}]
    selected = None
    if case == "scope_empty":
        scope["packages"] = []
    elif case == "inventory_empty":
        inventory = []
    elif case == "scope_duplicate":
        scope["packages"] *= 2
    elif case == "inventory_duplicate":
        inventory *= 2
    elif case == "unknown":
        selected = ["unknown"]
    else:
        scope["packages"][0]["name"] = "different"
    with pytest.raises(ValueError, match="scope|inventory|Selected"):
        select_inventory(scope, inventory, selected)


@pytest.mark.parametrize("trials", [None, []])
@pytest.mark.parametrize("custom_build", [False, None, "true"])
def test_upstream_inventory_cannot_self_exempt_as_custom_build(trials, custom_build):
    package = {
        "name": "demo", "repository": "https://github.com/owner/demo",
        "custom_build": custom_build,
    }
    inventory = [{"name": "demo", "status": "custom build; preserved local source/build records"}]
    if trials is not None:
        inventory[0]["trials"] = trials
    with pytest.raises(ValueError, match="scope.*custom_build|Upstream.*trials"):
        select_inventory({"packages": [package]}, inventory, None)


def test_custom_build_exclusion_requires_explicit_independent_scope_flag():
    package = {
        "name": "demo", "repository": "https://github.com/owner/demo", "custom_build": True,
    }
    inventory = [{"name": "demo", "status": "custom build; preserved local source/build records"}]
    expected, selected = select_inventory({"packages": [package]}, inventory, None)
    assert expected == {"demo": "https://github.com/owner/demo"}
    assert selected == inventory
