"""Evidence and refusal contracts for #1457 and the #1482 review findings."""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

import pytest

from scripts.adhoc import build_upstream_acquisition_inventory_20261019 as audit


def lock_fixture() -> dict:
    """Use an actual marker split and transitive dependency rather than a mock."""
    return {
        "package": [
            {
                "name": "microgrowagents",
                "version": "1",
                "source": {"editable": "."},
                "dependencies": [
                    {"name": "a", "version": "1", "marker": "sys_platform == 'linux'"},
                    {"name": "a", "version": "2", "marker": "sys_platform == 'darwin'"},
                ],
            },
            {"name": "a", "version": "1", "source": {"registry": "https://pypi.org/simple"}, "dependencies": [{"name": "b"}]},
            {"name": "a", "version": "2", "source": {"registry": "https://pypi.org/simple"}, "dependencies": [{"name": "b"}]},
            {"name": "b", "version": "3", "source": {"registry": "https://pypi.org/simple"}},
        ]
    }


def test_closure_uses_explicit_target_and_preserves_transitive_edges() -> None:
    linux, linux_edges = audit.dependency_closure(lock_fixture(), audit.LINUX)
    mac, _ = audit.dependency_closure(lock_fixture(), audit.MACOS)
    assert {p["name"]: p["version"] for p in linux} == {"a": "1", "b": "3"}
    assert {p["name"]: p["version"] for p in mac} == {"a": "2", "b": "3"}
    assert ("a", "b") in {(e["from"], e["to"]) for e in linux_edges}


@pytest.mark.parametrize("mode", ["duplicate", "missing", "ambiguous"])
def test_closure_refuses_nonunique_or_missing_dependency(mode: str) -> None:
    lock = lock_fixture()
    if mode == "duplicate":
        lock["package"].append(copy.deepcopy(lock["package"][-1]))
    elif mode == "missing":
        lock["package"].pop()
    else:
        lock["package"][0]["dependencies"][0].pop("version")
    with pytest.raises(ValueError):
        audit.dependency_closure(lock, audit.LINUX)


def test_missing_marker_environment_is_not_taken_from_host() -> None:
    lock = lock_fixture()
    lock["package"][0]["dependencies"][0]["marker"] = "platform_release == 'mystery'"
    with pytest.raises(ValueError, match="unsupported marker"):
        audit.dependency_closure(lock, audit.LINUX)


def test_installed_versions_must_cover_the_whole_closure() -> None:
    packages, _ = audit.dependency_closure(lock_fixture(), audit.LINUX)
    with pytest.raises(ValueError, match="installed"):
        audit.check_installed(packages, {"a": "1"})
    with pytest.raises(ValueError, match="installed"):
        audit.check_installed(packages, {"a": "2", "b": "3"})
    audit.check_installed(packages, {"a": "1", "b": "3"})


def wheel_row(filename: str) -> dict:
    return {"url": f"https://files.pythonhosted.org/{filename}", "hash": "sha256:" + "1" * 64, "size": 100}


def test_unique_lock_wheel_is_proposal_not_historical_archive_proof() -> None:
    package = {"name": "six", "version": "1.17.0", "source": {"registry": "https://pypi.org/simple"}, "wheels": [wheel_row("six-1.17.0-py2.py3-none-any.whl")]}
    row = audit.choose_artifact(package, audit.MACOS, None, None, {})
    assert row["proposal"]["basis"] == "unique_locked_pure_wheel"
    assert row["historical_identity"]["whole_archive_verified"] is False
    assert row["retained_archive"] is None


def test_multiple_python_wheels_remain_unresolved_without_installed_tag() -> None:
    package = {"name": "multiprocess", "version": "0.70.18", "source": {"registry": "https://pypi.org/simple"}, "wheels": [wheel_row(f"multiprocess-0.70.18-py{v}-none-any.whl") for v in (312, 313)]}
    mac = audit.choose_artifact(package, audit.MACOS, None, None, {})
    assert mac["proposal"] is None
    assert mac["historical_identity"]["status"] == "unresolved_wheel_choice"
    linux = audit.choose_artifact(package, audit.LINUX, {"tags": ["py313-none-any"]}, None, {})
    assert linux["proposal"]["basis"] == "installed_wheel_tag_and_lock"
    assert linux["historical_identity"]["whole_archive_verified"] is False


def test_source_only_is_not_silently_replaced_by_a_built_wheel() -> None:
    package = {"name": "pytest-logging", "version": "2015.11.4", "source": {"registry": "https://pypi.org/simple"}, "sdist": {"url": "https://files.pythonhosted.org/a.tar.gz", "hash": "sha256:" + "1" * 64, "size": 3}}
    row = audit.choose_artifact(package, audit.LINUX, None, None, {})
    assert row["proposal"] is None
    assert row["historical_identity"]["status"] == "source_build_archive_unresolved"


def test_custom_dependency_requires_exact_custom_contract_binding() -> None:
    package = {"name": "numpy", "version": "2+custom", "source": {"path": "wheels/numpy-2+custom.whl"}}
    with pytest.raises(ValueError, match="custom"):
        audit.choose_artifact(package, audit.LINUX, None, None, {})


def test_reviewed_native_hash_must_exist_in_lock() -> None:
    package = {"name": "wrapt", "version": "2", "source": {"registry": "https://pypi.org/simple"}, "wheels": [wheel_row("wrapt-2-cp313-cp313-macosx_11_0_arm64.whl")]}
    with pytest.raises(ValueError, match="reviewed"):
        audit.choose_artifact(package, audit.MACOS, None, {"filename": "wrapt-2-cp313-cp313-macosx_11_0_arm64.whl", "sha256": "2" * 64}, {})


def make_wheel(path: Path, timestamp: tuple[int, int, int, int, int, int], payload: bytes = b"same") -> None:
    with zipfile.ZipFile(path, "w") as archive:
        for name, value in [("sample/__init__.py", payload), ("sample-1.dist-info/RECORD", b"record")]:
            archive.writestr(zipfile.ZipInfo(name, timestamp), value)


def test_zip_identity_is_distinct_from_identical_member_payloads(tmp_path: Path) -> None:
    first, second = tmp_path / "a.whl", tmp_path / "b.whl"
    make_wheel(first, (2026, 1, 1, 0, 0, 0))
    make_wheel(second, (2026, 2, 1, 0, 0, 0))
    a, b = audit.archive_inventory(first), audit.archive_inventory(second)
    assert a["sha256"] != b["sha256"]
    assert a["members"] == b["members"]
    make_wheel(tmp_path / "changed.whl", (2026, 2, 1, 0, 0, 0), b"changed")
    assert audit.archive_inventory(tmp_path / "changed.whl")["members"] != a["members"]


def test_duplicate_zip_members_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "a.whl"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("same", b"1")
        with pytest.warns(UserWarning):
            archive.writestr("same", b"2")
    with pytest.raises(ValueError, match="duplicate"):
        audit.archive_inventory(path)


def test_draft_inventory_cannot_be_installed() -> None:
    with pytest.raises(ValueError, match="non-installable"):
        audit.require_installable({"installable": True, "status": "approved"})


def test_input_pin_rejects_changed_bytes(tmp_path: Path) -> None:
    path = tmp_path / "source"
    path.write_bytes(b"source")
    assert audit.pinned_bytes(path, hashlib.sha256(b"source").hexdigest()) == b"source"
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="hash"):
        audit.pinned_bytes(path, hashlib.sha256(b"source").hexdigest())


def test_output_directory_refuses_symlink_ancestor(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        audit.fresh_output(alias / "packet")
    assert list(outside.iterdir()) == []


def test_explicit_extras_are_refused_and_package_forks_are_respected() -> None:
    lock = lock_fixture()
    lock["package"][0]["dependencies"][0].pop("version")
    lock["package"][1]["resolution-markers"] = ["sys_platform == 'linux'"]
    lock["package"][2]["resolution-markers"] = ["sys_platform == 'darwin'"]
    assert audit.dependency_closure(lock, audit.LINUX)[0][0]["version"] == "1"
    lock["package"][0]["dependencies"][0]["extra"] = ["optional"]
    with pytest.raises(ValueError, match="extras"):
        audit.dependency_closure(lock, audit.LINUX)


def test_conflicting_installed_tag_is_not_silently_ignored() -> None:
    """Refuse an incompatible installed tag as a unique-lock proposal (#1482 F2)."""
    package = {"name": "sample", "version": "1", "source": {"registry": "https://pypi.org/simple"}, "wheels": [wheel_row("sample-1-py3-none-any.whl")]}
    row = audit.choose_artifact(package, audit.LINUX, {"tags": ["py312-none-any"]}, None, {})
    assert row["historical_identity"]["status"] == "installed_tag_conflicts_locked_wheel"
    assert row["proposal"] is None


def test_matching_payload_does_not_require_installer_rewritten_record(tmp_path: Path) -> None:
    site = tmp_path / "site"
    (site / "sample").mkdir(parents=True)
    (site / "sample-1.dist-info").mkdir()
    (site / "sample/__init__.py").write_bytes(b"same")
    (site / "sample-1.dist-info/RECORD").write_bytes(b"installer additions")
    path = tmp_path / "sample.whl"
    make_wheel(path, (2026, 1, 1, 0, 0, 0))
    inventory = audit.archive_inventory(path)
    comparison = audit.compare_installed_payload(site, inventory["members"])
    assert comparison["all_non_record_payloads_match"] is True
    assert comparison["record_excluded"] == ["sample-1.dist-info/RECORD"]
    (site / "sample/__init__.py").write_bytes(b"different")
    assert audit.compare_installed_payload(site, inventory["members"])["all_non_record_payloads_match"] is False


def test_retained_summary_cannot_claim_extra_verified_rows() -> None:
    manifest = {"profiles": {audit.LINUX: {"rows": [{"historical_identity": {"status": "unresolved"}}]}}}
    receipt = {"profile_row_counts": {audit.LINUX: 2}, "identity_status_counts": {audit.LINUX: {"unresolved": 1}}}
    with pytest.raises(ValueError, match="summary"):
        audit.check_summary(manifest, receipt)


def test_consumed_input_sources_are_derived_from_bound_observations() -> None:
    observations = {
        "source_audits": {audit.LINUX: {"path": audit.AUDITS[audit.LINUX][0], "sha256": "0" * 64}},
        "installed_metadata": {}, "archives": {},
    }
    with pytest.raises(ValueError, match="source audit"):
        audit.consumed_from_observations(observations)


REPO = Path(__file__).resolve().parents[1]
PACKET = REPO / audit.BASE / "upstream-acquisition-inventory"


def test_committed_packet_replays_offline_with_scoped_identity_limits() -> None:
    result = audit.verify_packet(REPO, PACKET)
    assert result["installable"] is False
    manifest = json.loads((PACKET / "inventory.json").read_bytes())
    assert {p: v["complete_dependency_count"] for p, v in manifest["profiles"].items()} == {audit.LINUX: 70, audit.MACOS: 70}
    mac = {r["name"]: r for r in manifest["profiles"][audit.MACOS]["rows"]}
    assert mac["multiprocess"]["proposal"] is None
    assert mac["pytest-logging"]["proposal"] is None
    assert mac["numpy"]["historical_identity"]["native_evidence"]["matched_native_count"] == 19
    assert len(mac["numpy"]["historical_identity"]["native_evidence"]["unbound_static_members"]) == 2
    comparison = manifest["pytest_logging_comparison"]
    assert comparison["member_payloads_equal"] is True
    assert comparison["whole_archives_equal"] is False
    assert comparison["retained_linux_installed_payload"]["all_non_record_payloads_match"] is True


@pytest.mark.parametrize("mutation", ["missing", "extra", "summary", "self_consistent_observation", "proposal", "consumed_input", "scope"])
def test_offline_packet_refuses_tampered_evidence(tmp_path: Path, mutation: str) -> None:
    packet = tmp_path / "packet"
    shutil.copytree(PACKET, packet)
    receipt = json.loads((packet / "receipt.json").read_bytes())
    if mutation == "missing":
        (packet / "candidate.lock").unlink()
    elif mutation == "extra":
        (packet / "unlisted.txt").write_text("extra")
    elif mutation == "summary":
        receipt["profile_row_counts"][audit.LINUX] = 71
    elif mutation == "consumed_input":
        receipt["consumed_inputs"][audit.SOURCE_PREFIX + "uv.lock"] = "0" * 64
    elif mutation == "scope":
        receipt["candidate_code_executed"] = True
    else:
        filename = "observations.json" if mutation == "self_consistent_observation" else "inventory.json"
        value = json.loads((packet / filename).read_bytes())
        if filename == "observations.json":
            value["installed_versions"][audit.MACOS]["multiprocess"] = "0.70.19"
        else:
            value["profiles"][audit.MACOS]["rows"][0]["historical_identity"]["whole_archive_verified"] = True
        data = audit.encoded(value)
        (packet / filename).write_bytes(data)
        receipt["files"][filename] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    (packet / "receipt.json").write_bytes(audit.encoded(receipt))
    with pytest.raises((ValueError, FileNotFoundError)):
        audit.verify_packet(REPO, packet)


def test_offline_receipt_symlink_is_refused(tmp_path: Path) -> None:
    """The receipt obeys the packet input boundary too (#1482 F1)."""
    packet = tmp_path / "packet"
    shutil.copytree(PACKET, packet)
    outside = tmp_path / "outside-receipt.json"
    outside.write_bytes((packet / "receipt.json").read_bytes())
    (packet / "receipt.json").unlink()
    (packet / "receipt.json").symlink_to(outside)
    with pytest.raises(ValueError, match="symlink"):
        audit.verify_packet(REPO, packet)
