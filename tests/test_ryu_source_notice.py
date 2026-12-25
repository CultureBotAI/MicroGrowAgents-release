"""Exact-source and non-election regressions for the #1462 Ryu supplement."""

import importlib.util
import io
import json
from pathlib import Path
import tarfile

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/adhoc/recover_ryu_source_notice_20261019.py"
SPEC = importlib.util.spec_from_file_location("ryu_notice", SCRIPT)
assert SPEC and SPEC.loader
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def archive(rows: list[tuple[str, bytes]]) -> bytes:
    """Create real regular tar members, preserving duplicate names."""
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:gz") as output:
        for name, raw in rows:
            item = tarfile.TarInfo(name)
            item.size = len(raw)
            output.addfile(item, io.BytesIO(raw))
    return stream.getvalue()


def test_archive_requires_exact_pin_and_complete_unique_sources() -> None:
    rows = [(audit.PREFIX + "ryu/" + name, name.encode()) for name in audit.FILES]
    rows += [(audit.PREFIX + "LICENSE-Boost", b"full Boost"),
             ("scipy-1.16.3/LICENSES_bundled.txt", b"Name: ryu\nLicense: BSL-1.0\n")]
    raw = archive(rows)
    selected = audit.scipy_members(raw, audit.sha(raw))
    assert set(selected) == {name for name, _ in rows}
    with pytest.raises(ValueError, match="hash"):
        audit.scipy_members(raw, "0" * 64)
    for changed in (rows[:-1], rows + [rows[0]], rows[1:]):
        payload = archive(changed)
        with pytest.raises(ValueError):
            audit.scipy_members(payload, audit.sha(payload))


def test_source_inventory_does_not_assert_absent_apache_without_checking() -> None:
    rows = [(audit.PREFIX + "ryu/" + name, name.encode()) for name in audit.FILES]
    rows += [(audit.PREFIX + "LICENSE-Boost", b"full Boost"),
             ("scipy-1.16.3/LICENSES_bundled.txt", b"Name: ryu\nLicense: BSL-1.0\n")]
    for extra in (audit.PREFIX + "LICENSE-Apache2", audit.PREFIX + "ryu/unlisted.c"):
        raw = archive(rows + [(extra, b"unexpected")])
        with pytest.raises(ValueError, match="inventory"):
            audit.scipy_members(raw, audit.sha(raw))


def test_comparison_preserves_differences_and_never_claims_consumed_revision() -> None:
    local = {name: name.encode() for name in audit.FILES}
    candidate = dict(local)
    candidate["ryu.h"] += b" changed"
    rows = audit.compare(local, candidate, audit.FILES)
    assert next(row for row in rows if row["path"] == "ryu.h")["comparison"] == "different"
    assert all(row["scope"] == "source byte comparison; consumed upstream revision unproved" for row in rows)
    for names, values in (((), {}), (("ryu.h", "ryu.h"), candidate), (audit.FILES, {})):
        with pytest.raises(ValueError):
            audit.compare(local, values, names)


@pytest.mark.parametrize("url", [
    "http://raw.githubusercontent.com/ulfjack/ryu/master/LICENSE-Apache2",
    "https://raw.githubusercontent.com.evil.example/ulfjack/ryu/x",
    "https://raw.githubusercontent.com/ulfjack/ryu/master/LICENSE-Apache2",
    "https://raw.githubusercontent.com/user/repo/" + "a" * 40 + "/x",
])
def test_fetch_url_must_be_one_exact_declared_immutable_input(url: str) -> None:
    with pytest.raises(ValueError):
        audit.validate_url(url)


def test_output_and_offline_inputs_reject_symlinks(tmp_path: Path) -> None:
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        audit.new_directory(link / "output")
    assert not (real / "output").exists()
    with pytest.raises(FileExistsError):
        audit.new_directory(real)


def test_replayed_bytes_must_match_acquisition_receipt(tmp_path: Path) -> None:
    (tmp_path / "sample").write_bytes(b"changed")
    receipt = {"sample": {"sha256": audit.sha(b"original"), "bytes": 8,
                          "url": audit.urls(("ryu.h",))["fmm--ryu.h"]}}
    with pytest.raises(ValueError, match="acquisition"):
        audit.replay_input(tmp_path, "sample", receipt)


def test_commit_metadata_is_bound_to_expected_commit() -> None:
    with pytest.raises(ValueError, match="commit"):
        audit.commit_record({"sha": "0" * 40}, audit.FMM_COMMIT)


def test_redirects_cannot_change_source_endpoint() -> None:
    with pytest.raises(ValueError, match="Redirect"):
        audit.NoRedirect().redirect_request(None, None, 302, "redirect", {}, "https://example.org/other")


def test_committed_packet_is_bound_to_reviewed_full_sources_and_notices() -> None:
    packet = SCRIPT.parents[2] / "provenance/license_audit/20261019/ryu-source-notice"
    raw = (packet / "receipt.json").read_bytes()
    assert audit.sha(raw) == "9354e3461cff7a9301efe383b052f9f1e242071c564d2e5a0f8595ac2d2b0a06"
    receipt = json.loads(raw)
    assert receipt["helper_sha256"] == audit.sha(SCRIPT.read_bytes())
    assert receipt["canary"] is False and receipt["input_bytes_unchanged"] is True
    acquisition = (packet / "acquisition.json").read_bytes()
    assert audit.sha(acquisition) == receipt["acquisition_sha256"]
    inputs = json.loads(acquisition)["inputs"]
    assert {name: row["url"] for name, row in inputs.items()} == audit.urls(audit.FILES)
    for name, row in receipt["materials"].items():
        value = (packet / name).read_bytes()
        assert audit.sha(value) == row["sha256"] and len(value) == row["bytes"]
    actual = {str(path.relative_to(packet)) for path in packet.rglob("*") if path.is_file()}
    assert actual - {"README.md", "receipt.json", "acquisition.json"} == set(receipt["materials"])
    for label in audit.REPOSITORIES:
        rows = receipt["comparisons"][label]
        assert {row["path"] for row in rows} == set(audit.FILES) and len(rows) == len(audit.FILES)
        assert all(row["comparison"] == "identical" for row in rows)
        for row in rows:
            assert row["upstream_sha256"] == audit.sha((packet / "materials" / (label + "--" + row["path"])).read_bytes())
            assert row["scipy_sha256"] == row["upstream_sha256"]
    assert (packet / "materials/fmm--LICENSE-Apache2").read_bytes() == (packet / "materials/ryu--LICENSE-Apache2").read_bytes()
    bundled = (packet / "materials/scipy-1.16.3-LICENSES_bundled.txt").read_text()
    assert "License: BSL-1.0" in bundled.split("Name: ryu\n", 1)[1].split("\n\n", 1)[0]
