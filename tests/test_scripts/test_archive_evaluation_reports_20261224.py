"""The archive of the evaluation reports and receipts of the Codex units cohort v1.1 (#2338).

The execution account of that cohort indexes four report folders and two receipts that neither
release held. The owner decided on 2026-12-23 that they go into the deposit, the preservation
receipt as a copy with the user name of its home path masked. Zenodo takes at most 100 files in
one record, so they ship as one archive. These tests cover the script that packs and records
it, on small real files, and the tracked record against the account.
"""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from scripts.adhoc import archive_evaluation_reports_20261224 as reports

REPO_ROOT = Path(__file__).resolve().parents[2]
HOME = "/Users/" + "someone/work/checkout"
MASKED = "outputs/preservation.masked.json"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write(path: Path, data: bytes) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return {"sha256": _sha256(data), "size_bytes": len(data)}


def _folder(root: Path, folder: str, files: dict[str, bytes]) -> str:
    """Write a report folder with its MANIFEST.json; return the manifest's SHA-256."""
    listed = [{"path": name, **_write(root / folder / name, data)} for name, data in sorted(files.items())]
    manifest = json.dumps({"files": listed, "metadata": {}, "schema_version": 1}, indent=2, sort_keys=True) + "\n"
    return str(_write(root / folder / "MANIFEST.json", manifest.encode())["sha256"])


@pytest.fixture
def data_root(tmp_path: Path) -> Path:
    """A checkout with two report folders, two receipts and the account that indexes them."""
    root = tmp_path / "checkout"
    report = _folder(root, "outputs/run/reports/final", {"summary.json": b'{"valid": 2}\n', "table.tsv": b"a\tb\n1\t2\n"})
    plots = _folder(root, "outputs/plots", {"plot.png": b"\x89PNG\r\n\x1a\nnot really"})
    audit = _write(root / "outputs/audit.json", b'{"status": "MEASURED"}\n')
    receipt = json.dumps(
        {"destinations": [{"root": HOME, "files": {"a": "1"}}, {"root": "/private/tmp/copy", "files": {}}]},
        indent=2,
    )
    preservation = _write(root / "outputs/preservation.json", (receipt + "\n").encode())
    account = {
        "cohort": "a-cohort",
        "audit_receipt": {"path": "outputs/audit.json", "sha256": audit["sha256"]},
        "preservation_receipt": {"path": "outputs/preservation.json", "sha256": preservation["sha256"]},
        "registration": {"path": "provenance/runs.json", "sha256": "0" * 64},
        "reports": {
            "report": {"path": "outputs/run/reports/final", "manifest_sha256": report},
            "visualizations": {"path": "outputs/plots", "manifest_sha256": plots},
        },
    }
    _write(root / reports.ACCOUNT, (json.dumps(account, indent=2) + "\n").encode())
    return root


def _account(root: Path) -> dict[str, Any]:
    return json.loads((root / reports.ACCOUNT).read_text(encoding="utf-8"))


def _packed(root: Path) -> bytes:
    account = _account(root)
    return reports.pack(account, reports.read_sources(account, root))


def _members(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as packed:
        return {name: packed.read(name) for name in packed.namelist()}


def _repacked(members: dict[str, bytes]) -> bytes:
    """An archive of these members in the order given, written as the script writes one."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as packed:
        for name, data in members.items():
            reports._entry(name, data, packed)
    return buffer.getvalue()


# --- what goes in --------------------------------------------------------------------------------


def test_the_items_are_the_report_folders_and_the_two_receipts(data_root: Path) -> None:
    items = reports.indexed_items(_account(data_root))
    assert [(item["indexed_as"], item["kind"]) for item in items] == [
        ("reports.report", "folder"),
        ("reports.visualizations", "folder"),
        ("audit_receipt", "file"),
        ("preservation_receipt", "masked_copy"),
    ]
    # The registration is in the code release, so it is not one of them.
    assert all(item["path"].startswith("outputs/") for item in items)


def test_the_archive_holds_a_readme_and_every_file_at_its_repository_path(data_root: Path) -> None:
    members = _members(_packed(data_root))
    assert list(members) == [reports.README_NAME, *sorted(set(members) - {reports.README_NAME})]
    assert set(members) - {reports.README_NAME} == {
        "outputs/run/reports/final/MANIFEST.json",
        "outputs/run/reports/final/summary.json",
        "outputs/run/reports/final/table.tsv",
        "outputs/plots/MANIFEST.json",
        "outputs/plots/plot.png",
        "outputs/audit.json",
        MASKED,
    }
    for name, data in members.items():
        if name not in (reports.README_NAME, MASKED):
            assert data == (data_root / name).read_bytes(), name
    assert members[reports.README_NAME].decode("utf-8") == reports.readme(_account(data_root))


def test_the_receipt_goes_in_as_a_copy_that_differs_in_the_user_name_only(data_root: Path) -> None:
    members = _members(_packed(data_root))
    assert "outputs/preservation.json" not in members
    masked = members[MASKED].decode("utf-8")
    assert "/Users/" + "someone" not in masked and "/Users/<user>/work/checkout" in masked
    original = (data_root / "outputs/preservation.json").read_text(encoding="utf-8")
    assert masked.replace("/Users/<user>", "/Users/" + "someone") == original
    assert json.loads(masked)["destinations"][1] == {"root": "/private/tmp/copy", "files": {}}


def test_the_archive_depends_on_the_files_alone(data_root: Path) -> None:
    """Stored uncompressed, with fixed times and names in order: packing twice gives the same bytes."""
    first = _packed(data_root)
    assert first == _packed(data_root)
    with zipfile.ZipFile(io.BytesIO(first)) as packed:
        infos = packed.infolist()
    assert all(info.compress_type == zipfile.ZIP_STORED for info in infos)
    assert {info.date_time for info in infos} == {(1980, 1, 1, 0, 0, 0)}
    sizes = {info.filename: info.file_size for info in infos}
    assert len(first) == reports.stored_size(sizes)
    # A text file inside is readable in the archive's own bytes, so a scan of the archive reads it.
    assert b'{"status": "MEASURED"}' in first


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("manifest", "not the manifest the account indexes"),
        ("listed", "not the bytes its folder's manifest lists"),
        ("unlisted", "not the files the account indexes"),
        ("missing", "not the files the account indexes"),
        ("receipt", "not the bytes the account indexes"),
        ("original", "not the bytes the account indexes"),
    ],
)
def test_a_file_that_is_not_the_indexed_one_is_refused(data_root: Path, change: str, message: str) -> None:
    folder = data_root / "outputs/run/reports/final"
    if change == "manifest":
        (folder / "MANIFEST.json").write_bytes((folder / "MANIFEST.json").read_bytes() + b"\n")
    elif change == "listed":
        (folder / "table.tsv").write_bytes(b"a\tb\n1\t3\n")
    elif change == "unlisted":
        (folder / "notes.txt").write_bytes(b"not listed\n")
    elif change == "missing":
        (folder / "table.tsv").unlink()
    elif change == "receipt":
        (data_root / "outputs/audit.json").write_bytes(b'{"status": "OTHER"}\n')
    else:
        (data_root / "outputs/preservation.json").write_bytes(b'{"root": "' + HOME.encode() + b'/other"}\n')
    account = _account(data_root)
    with pytest.raises(ValueError, match=message):
        reports.pack(account, reports.read_sources(account, data_root))


def test_a_receipt_without_a_home_path_is_refused(data_root: Path) -> None:
    """A copy called masked must have had something to mask."""
    data = b'{"destinations": []}\n'
    (data_root / "outputs/preservation.json").write_bytes(data)
    account = _account(data_root)
    account["preservation_receipt"]["sha256"] = _sha256(data)
    with pytest.raises(ValueError, match="no home path to mask"):
        reports.read_sources(account, data_root)


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b'{"root": "' + HOME.encode() + b'"}\n', "holds a home path"),
        (b"/Users/<user>/work not json\n", "not JSON"),
        (b'{"root": "/private/tmp/copy"}\n', "no masked home path"),
    ],
)
def test_a_masked_copy_that_is_not_one_is_refused(data_root: Path, content: bytes, message: str) -> None:
    account = _account(data_root)
    sources = reports.read_sources(account, data_root)
    sources[MASKED] = content
    with pytest.raises(ValueError, match=message):
        reports.pack(account, sources)


# --- the record ----------------------------------------------------------------------------------


def test_the_record_gives_the_archive_its_members_and_both_identities_of_the_receipt(data_root: Path) -> None:
    data = _packed(data_root)
    account_bytes = (data_root / reports.ACCOUNT).read_bytes()
    record = reports.record(data, data_root)
    assert record["archive"] == {
        "repository_path": reports.ARCHIVE, "sha256": _sha256(data), "size_bytes": len(data),
    }
    assert record["account"] == {
        "cohort": "a-cohort", "path": reports.ACCOUNT, "sha256": _sha256(account_bytes), "size_bytes": len(account_bytes),
    }
    members = _members(data)
    assert [member["name"] for member in record["members"]] == list(members)
    for member in record["members"]:
        content = members[member["name"]]
        assert (member["sha256"], member["size_bytes"]) == (_sha256(content), len(content)), member["name"]
    by_name = {member["name"]: member for member in record["members"]}
    assert by_name["outputs/plots/plot.png"]["pinned_by"] == "the MANIFEST.json of its folder"
    assert by_name["outputs/plots/MANIFEST.json"]["pinned_by"] == f"reports.visualizations in {reports.ACCOUNT}"
    assert by_name["outputs/audit.json"]["pinned_by"] == f"audit_receipt in {reports.ACCOUNT}"
    assert "pinned_by" not in by_name[reports.README_NAME] and "pinned_by" not in by_name[MASKED]
    (masked,) = [item for item in record["items"] if item["kind"] == "masked_copy"]
    assert masked["original"] == {
        "path": "outputs/preservation.json", "sha256": _account(data_root)["preservation_receipt"]["sha256"],
    }
    assert masked["copy"] == {
        "name": MASKED, "sha256": by_name[MASKED]["sha256"], "size_bytes": by_name[MASKED]["size_bytes"],
    }
    assert masked["home_paths_masked"] == 1
    assert record["totals"] == {
        "items": 4,
        "members": 8,
        "files_the_account_indexes": 7,
        "member_bytes": sum(member["size_bytes"] for member in record["members"]),
    }
    assert "/Users/" + "someone" not in reports.render(record)


@pytest.mark.parametrize("change", ["compressed", "reordered", "another README", "an extra file"])
def test_an_archive_this_script_did_not_pack_is_refused(data_root: Path, change: str) -> None:
    members = _members(_packed(data_root))
    if change == "compressed":
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as packed:
            for name, data in members.items():
                packed.writestr(name, data)
        data = buffer.getvalue()
    elif change == "reordered":
        data = _repacked(dict(reversed(list(members.items()))))
    elif change == "another README":
        data = _repacked({**members, reports.README_NAME: b"other text\n"})
    else:
        data = _repacked({**members, "outputs/extra.json": b"{}\n"})
    with pytest.raises(ValueError, match="not the archive this script packs|not the files the account indexes"):
        reports.record(data, data_root)


def test_the_masked_copy_is_checked_against_the_original_when_it_is_at_hand(data_root: Path) -> None:
    data = _packed(data_root)
    original = (data_root / "outputs/preservation.json").read_bytes()
    account = _account(data_root)
    assert reports.masked_from(data, account, original) == 1
    with pytest.raises(ValueError, match="not the bytes the account indexes"):
        reports.masked_from(data, account, original + b"\n")
    # A copy that hides more than the user name is not the masking of its original.
    members = _members(data)
    members[MASKED] = members[MASKED].replace(b"/private/tmp/copy", b"/private/tmp/else")
    with pytest.raises(ValueError, match="not the masked copy of its original"):
        reports.masked_from(_repacked(members), account, original)


def test_the_steps_write_only_to_absent_paths_and_check_compares(data_root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    archive, output = tmp_path / "out" / "archive.zip", tmp_path / "record.json"
    common = ["--repository", str(data_root)]
    assert reports.main(["pack", "--data-root", str(data_root), "--output", str(archive), *common]) == 0
    packed = json.loads(capsys.readouterr().out)
    assert packed == {"sha256": _sha256(archive.read_bytes()), "size_bytes": archive.stat().st_size}
    with pytest.raises(FileExistsError):
        reports.main(["pack", "--data-root", str(data_root), "--output", str(archive), *common])
    assert reports.main(["record", "--archive", str(archive), "--output", str(output), *common]) == 0
    with pytest.raises(FileExistsError):
        reports.main(["record", "--archive", str(archive), "--output", str(output), *common])
    capsys.readouterr()
    # check reads the record at its tracked path under --repository.
    tracked = data_root / reports.RECORD
    tracked.parent.mkdir(parents=True)
    tracked.write_bytes(output.read_bytes())
    assert reports.main(["check", "--archive", str(archive), "--data-root", str(data_root), *common]) == 0
    assert json.loads(capsys.readouterr().out) == {"record": "identical", "masked copy": "the masking of its original"}
    tracked.write_text(tracked.read_text(encoding="utf-8").replace("a-cohort", "b-cohort"), encoding="utf-8")
    assert reports.main(["check", "--archive", str(archive), *common]) == 1
    assert json.loads(capsys.readouterr().out)["record"] == "different"


# --- the tracked record --------------------------------------------------------------------------


def _tracked() -> dict[str, Any]:
    return json.loads((REPO_ROOT / reports.RECORD).read_text(encoding="utf-8"))


def test_the_tracked_record_holds_the_six_items_the_account_indexes() -> None:
    record = _tracked()
    account_bytes = (REPO_ROOT / reports.ACCOUNT).read_bytes()
    account = json.loads(account_bytes)
    assert record["account"]["sha256"] == _sha256(account_bytes)
    assert [item["indexed_as"] for item in record["items"]] == [
        "reports.descriptives", "reports.report", "reports.unit_diagnostic", "reports.visualizations",
        "audit_receipt", "preservation_receipt",
    ]
    by_name = {member["name"]: member for member in record["members"]}
    for key, entry in account["reports"].items():
        assert by_name[f"{entry['path']}/MANIFEST.json"]["sha256"] == entry["manifest_sha256"], key
    assert by_name[account["audit_receipt"]["path"]]["sha256"] == account["audit_receipt"]["sha256"]
    (masked,) = [item for item in record["items"] if item["kind"] == "masked_copy"]
    assert masked["original"] == account["preservation_receipt"]
    assert masked["original"]["path"] not in by_name and masked["copy"]["name"] in by_name
    assert masked["copy"]["sha256"] != masked["original"]["sha256"] and masked["home_paths_masked"] == 1
    assert record["totals"]["items"] == 6 and record["totals"]["files_the_account_indexes"] == 21
    assert record["totals"]["members"] == len(record["members"]) == 22


def test_the_tracked_record_is_consistent_and_names_no_home_path() -> None:
    text = (REPO_ROOT / reports.RECORD).read_text(encoding="utf-8")
    record = json.loads(text)
    assert text == reports.render(record)
    assert "/Users/" not in text.replace("/Users/<user>", "") and "/home/" not in text
    sizes = {member["name"]: member["size_bytes"] for member in record["members"]}
    assert record["archive"]["size_bytes"] == reports.stored_size(sizes)
    assert record["archive"]["repository_path"] == reports.ARCHIVE
    assert record["totals"]["member_bytes"] == sum(sizes.values())
    readme = reports.readme(json.loads((REPO_ROOT / reports.ACCOUNT).read_text(encoding="utf-8"))).encode("utf-8")
    assert (sizes[reports.README_NAME], record["members"][0]["sha256"]) == (len(readme), _sha256(readme))
    assert record["made_by"] == reports.GENERATOR and record["issue"] == "#2338"
    assert "2026-12-23" in record["decision"] and "Nothing has been uploaded" in record["status"]


def test_the_readme_says_what_the_masked_copy_is_and_states_the_terms() -> None:
    account = json.loads((REPO_ROOT / reports.ACCOUNT).read_text(encoding="utf-8"))
    text = reports.readme(account)
    assert account["preservation_receipt"]["sha256"] in text and account["preservation_receipt"]["path"] in text
    assert reports.masked_name(account["preservation_receipt"]["path"]) in text
    for entry in account["reports"].values():
        assert entry["path"] + "/" in text
    assert reports.ACCOUNT in text and reports.RECORD in text
    assert "CC BY 4.0" in text and "written by AI models" in text
    assert "/Users/" not in text.replace("/Users/<user>", "")
    assert all(len(line) <= 100 for line in text.splitlines())
