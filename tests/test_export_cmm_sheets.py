"""export_cmm_sheets builds loader-compatible TSVs from Sheets API values (#508).

The pure frame-building logic is tested without the network; the round-trip test pins the
contract that matters — output written with to_csv(sep='\\t') survives the loader's
pd.read_csv(sep='\\t', dtype=str), including embedded tabs and quotes.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import export_cmm_sheets as ex  # noqa: E402


def test_short_rows_are_padded_to_the_header_width():
    # The Sheets API drops trailing empty cells, so data rows can be shorter than the header.
    frame = ex._tab_to_frame([["a", "b", "c"], ["1", "2"], ["3"]])
    assert list(frame.columns) == ["a", "b", "c"]
    assert frame.iloc[0].tolist() == ["1", "2", ""]
    assert frame.iloc[1].tolist() == ["3", "", ""]


def test_long_rows_are_truncated_to_the_header():
    frame = ex._tab_to_frame([["a", "b"], ["1", "2", "extra"]])
    assert list(frame.columns) == ["a", "b"]
    assert frame.iloc[0].tolist() == ["1", "2"]


def test_empty_input_returns_none():
    assert ex._tab_to_frame([]) is None


def test_output_round_trips_through_the_loader_reader(tmp_path):
    frame = ex._tab_to_frame([["id", "note"], ["x1", 'has\ttab and "quote"'], ["x2", ""]])
    p = tmp_path / "t.tsv"
    frame.to_csv(p, sep="\t", index=False)
    back = pd.read_csv(p, sep="\t", dtype=str, keep_default_na=False)
    assert list(back.columns) == ["id", "note"]
    assert back.iloc[0]["note"] == 'has\ttab and "quote"'


def test_filename_matches_the_loader_convention():
    # sheet_loader strips the BER_[A-Z]+_Data_for_AI_ prefix and _extended -> entity type.
    assert ex._filename("protocols") == "BER_CMM_Data_for_AI_protocols_extended.tsv"


class _FakeValuesCall:
    def __init__(self, values_by_tab, fail_on):
        self._values_by_tab = values_by_tab
        self._fail_on = fail_on

    def get(self, spreadsheetId, range):  # noqa: A002 - matches the real API's kwarg name
        tab = range.strip("'")
        if tab == self._fail_on:
            raise RuntimeError(f"simulated API failure fetching tab {tab!r}")
        return _FakeExecute({"values": self._values_by_tab[tab]})


class _FakeExecute:
    def __init__(self, payload):
        self._payload = payload

    def execute(self):
        return self._payload


class _FakeSpreadsheets:
    def __init__(self, tabs, values_by_tab, fail_on):
        self._tabs = tabs
        self._values_call = _FakeValuesCall(values_by_tab, fail_on)

    def get(self, spreadsheetId, fields):
        return _FakeExecute({"sheets": [{"properties": {"title": t}} for t in self._tabs]})

    def values(self):
        return self._values_call


class _FakeSheetsClient:
    def __init__(self, tabs, values_by_tab, fail_on=None):
        self._spreadsheets = _FakeSpreadsheets(tabs, values_by_tab, fail_on)

    def spreadsheets(self):
        return self._spreadsheets


class _FakeFiles:
    def get(self, fileId, fields, supportsAllDrives):
        return _FakeExecute({"modifiedTime": "2026-01-01T00:00:00Z", "name": "Fake Sheet"})


class _FakeDriveClient:
    def files(self):
        return _FakeFiles()


def _patch_clients(monkeypatch, tabs, values_by_tab, fail_on=None):
    monkeypatch.setattr(
        ex.service_account.Credentials, "from_service_account_file",
        classmethod(lambda cls, *a, **k: object()),
    )
    clients = {"sheets": _FakeSheetsClient(tabs, values_by_tab, fail_on), "drive": _FakeDriveClient()}
    monkeypatch.setattr(ex, "build", lambda name, version, credentials: clients[name])


def test_successful_export_writes_manifest_and_all_tabs(tmp_path, monkeypatch):
    """#572: a clean run produces every tab plus the manifest, in one place."""
    tabs = ["protocols", "organisms"]
    values_by_tab = {
        "protocols": [["id", "name"], ["p1", "Protocol A"]],
        "organisms": [["id", "name"], ["o1", "Org A"]],
    }
    _patch_clients(monkeypatch, tabs, values_by_tab)

    out_dir = tmp_path / "sheets_cmm"
    manifest = ex.export("fake-id", out_dir, tmp_path / "fake-creds.json")

    assert (out_dir / "EXPORT_MANIFEST.json").exists()
    assert (out_dir / ex._filename("protocols")).exists()
    assert (out_dir / ex._filename("organisms")).exists()
    assert manifest["tabs_exported"] == {"protocols": 1, "organisms": 1}
    # No stray temp directories left beside the finished export.
    assert [p.name for p in tmp_path.iterdir()] == ["sheets_cmm"]


def test_partial_api_failure_leaves_no_output_directory(tmp_path, monkeypatch):
    """#572: the reported defect -- a tab fetch fails partway through and used
    to leave out_dir with some TSVs and no manifest. Now out_dir must not
    exist at all afterward, and no temp directory is left behind either."""
    tabs = ["protocols", "organisms", "media"]
    values_by_tab = {
        "protocols": [["id", "name"], ["p1", "Protocol A"]],
        "organisms": [["id", "name"], ["o1", "Org A"]],
        "media": [["id", "name"], ["m1", "Medium A"]],
    }
    _patch_clients(monkeypatch, tabs, values_by_tab, fail_on="media")

    out_dir = tmp_path / "sheets_cmm"
    with pytest.raises(RuntimeError, match="simulated API failure"):
        ex.export("fake-id", out_dir, tmp_path / "fake-creds.json")

    assert not out_dir.exists(), "a failed export must not leave a partial directory behind"
    leftover_dirs = [p for p in tmp_path.iterdir() if p.is_dir()]
    assert leftover_dirs == [], f"temp export directory not cleaned up: {leftover_dirs}"


def test_partial_api_failure_does_not_touch_a_pre_existing_export(tmp_path, monkeypatch):
    """A refresh (just export-cmm-sheets over an already-populated out_dir)
    that fails partway must leave the PREVIOUS good export untouched, not a
    half-overwritten mix of old and new."""
    out_dir = tmp_path / "sheets_cmm"
    out_dir.mkdir()
    (out_dir / ex._filename("protocols")).write_text("id\tname\np0\tOld Protocol\n")
    (out_dir / "EXPORT_MANIFEST.json").write_text('{"tabs_exported": {"protocols": 1}}')

    tabs = ["protocols", "organisms"]
    values_by_tab = {
        "protocols": [["id", "name"], ["p1", "New Protocol"]],
        "organisms": [["id", "name"], ["o1", "Org A"]],
    }
    _patch_clients(monkeypatch, tabs, values_by_tab, fail_on="organisms")

    with pytest.raises(RuntimeError, match="simulated API failure"):
        ex.export("fake-id", out_dir, tmp_path / "fake-creds.json")

    assert (out_dir / ex._filename("protocols")).read_text() == "id\tname\np0\tOld Protocol\n"
    assert json.loads((out_dir / "EXPORT_MANIFEST.json").read_text()) == {
        "tabs_exported": {"protocols": 1}
    }
    leftover = [p for p in tmp_path.iterdir() if p.is_dir() and p != out_dir]
    assert leftover == [], f"temp/backup directory not cleaned up: {leftover}"


def test_successful_refresh_replaces_a_pre_existing_export(tmp_path, monkeypatch):
    """A successful refresh over an existing export must end with ONLY the
    new content -- the old directory must not linger under a backup name."""
    out_dir = tmp_path / "sheets_cmm"
    out_dir.mkdir()
    (out_dir / ex._filename("protocols")).write_text("id\tname\np0\tOld Protocol\n")
    (out_dir / "EXPORT_MANIFEST.json").write_text('{"tabs_exported": {"protocols": 1}}')

    tabs = ["protocols"]
    values_by_tab = {"protocols": [["id", "name"], ["p1", "New Protocol"]]}
    _patch_clients(monkeypatch, tabs, values_by_tab)

    ex.export("fake-id", out_dir, tmp_path / "fake-creds.json")

    back = pd.read_csv(out_dir / ex._filename("protocols"), sep="\t", dtype=str)
    assert back.iloc[0]["id"] == "p1"
    assert [p.name for p in tmp_path.iterdir()] == ["sheets_cmm"]
