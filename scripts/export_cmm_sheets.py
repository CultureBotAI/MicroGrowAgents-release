#!/usr/bin/env python3
"""Export the BER-CMM "Data for AI" Google Sheet tabs to data/sheets_cmm/*.tsv (#508).

This command explicitly refreshes local exports from the live source. ``just build-db``
never invokes it: builds preserve an existing ``data/sheets_cmm`` export as-is, or use the
16 approved TSVs in ``provenance/prereg/evidence_v1/sheets`` at their existing manifest
pins plus the publications tab (bibliographic metadata) pinned in
``provenance/sheets_cmm/MANIFEST.json`` (#1039). The tracked fallback never includes
publisher full texts. A refreshed export does not update either tracked copy.

The authoritative source is a PRIVATE Google Sheet shared with the culturebot-data-downloader
service account. This exports it with that SA (read-only), writing one TSV per tab named to the
convention the loader parses (``BER_[A-Z]+_Data_for_AI_`` prefix + ``_extended`` suffix stripped
to the entity type). Output is written with ``DataFrame.to_csv(sep='\\t')`` so it round-trips
through the loader's ``pd.read_csv(sep='\\t', dtype=str)``.

A sidecar ``EXPORT_MANIFEST.json`` records the spreadsheet id, its Drive ``modifiedTime``, the
export timestamp, and per-tab row counts — the sheet is live ("for editing"), so the pin matters
for reproducibility.

Usage::

    uv run python scripts/export_cmm_sheets.py                 # -> data/sheets_cmm/
    uv run python scripts/export_cmm_sheets.py --credentials path/to/sa.json --output-dir /tmp/x
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from google.oauth2 import service_account
from googleapiclient.discovery import build

REPO_ROOT = Path(__file__).resolve().parents[1]

#: The BER-CMM "Data for AI - for editing" spreadsheet (private; shared with the SA).
DEFAULT_SPREADSHEET_ID = "withheld-1602-27-not-public"

#: Same SA-key convention as scripts/gdoc/*.py; override with --credentials.
DEFAULT_SA = REPO_ROOT.parent.parent / "CultureBotHT" / "credentials" / "service_account.json"

#: Tabs deliberately NOT exported — a staging tab and a not-yet-loaded entity — so the output
#: matches the historical local export set. Export selection does not grant distribution approval.
SKIP_TABS = {"growth_preferences_pending", "input_material"}

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
]


def _filename(tab: str) -> str:
    return f"BER_CMM_Data_for_AI_{tab}_extended.tsv"


def _tab_to_frame(values: list[list[str]]) -> pd.DataFrame | None:
    """First row is the header; pad/truncate data rows to the header width."""
    if not values:
        return None
    header = [str(c) for c in values[0]]
    width = len(header)
    rows = []
    for raw in values[1:]:
        row = [str(c) for c in raw[:width]]
        row += [""] * (width - len(row))
        rows.append(row)
    return pd.DataFrame(rows, columns=header)


def export(spreadsheet_id: str, out_dir: Path, credentials: Path) -> dict:
    """Export every tab to ``out_dir``, atomically (#572).

    Every TSV plus ``EXPORT_MANIFEST.json`` is written into a temp directory
    first; ``out_dir`` is only ever replaced, in one rename, once the whole
    export has succeeded. A network/API error partway through a per-tab call
    must not leave a partial replacement. Builds consume an existing export
    without refreshing it; this separate explicit action leaves ``out_dir``
    unchanged on export failure or replaces it with the completed export.
    """
    creds = service_account.Credentials.from_service_account_file(str(credentials), scopes=SCOPES)
    sheets = build("sheets", "v4", credentials=creds)
    drive = build("drive", "v3", credentials=creds)

    modified = drive.files().get(
        fileId=spreadsheet_id, fields="modifiedTime,name", supportsAllDrives=True
    ).execute()

    meta = sheets.spreadsheets().get(
        spreadsheetId=spreadsheet_id, fields="sheets.properties.title"
    ).execute()
    tabs = [s["properties"]["title"] for s in meta["sheets"]]

    out_dir.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix=f".{out_dir.name}.", dir=out_dir.parent))
    try:
        per_tab: dict[str, int] = {}
        skipped: list[str] = []
        for tab in tabs:
            if tab in SKIP_TABS:
                skipped.append(tab)
                continue
            resp = sheets.spreadsheets().values().get(
                spreadsheetId=spreadsheet_id, range=f"'{tab}'"
            ).execute()
            frame = _tab_to_frame(resp.get("values", []))
            if frame is None or frame.empty:
                print(f"  SKIP {tab}: no data rows")
                continue
            path = tmp_dir / _filename(tab)
            frame.to_csv(path, sep="\t", index=False)
            per_tab[tab] = len(frame)
            print(f"  {tab:<28} {len(frame):>5} rows -> {path.name}")

        manifest = {
            "spreadsheet_id": spreadsheet_id,
            "spreadsheet_name": modified.get("name"),
            "source_modified_time": modified.get("modifiedTime"),
            "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "tabs_exported": per_tab,
            "tabs_skipped": skipped,
            "note": (
                "Live source; source_modified_time pins the sheet revision this export reflects. "
                "publications/ markdown is NOT produced here (separate corpus, #508)."
            ),
        }
        (tmp_dir / "EXPORT_MANIFEST.json").write_text(json.dumps(manifest, indent=2))

        # Swap the finished export into place. A plain rename can't replace a
        # non-empty directory (a refresh over an existing export), so move
        # the old one aside first and remove it only after the swap-in
        # succeeds -- out_dir is never observably missing or half-written,
        # even if the second rename itself somehow fails (restored below).
        backup_dir = None
        if out_dir.exists():
            backup_dir = Path(tempfile.mkdtemp(prefix=f".{out_dir.name}.old.", dir=out_dir.parent))
            backup_dir.rmdir()
            out_dir.rename(backup_dir)
        try:
            tmp_dir.rename(out_dir)
        except BaseException:
            if backup_dir is not None:
                backup_dir.rename(out_dir)
            raise
        if backup_dir is not None:
            shutil.rmtree(backup_dir)
    except BaseException:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise

    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--spreadsheet-id", default=DEFAULT_SPREADSHEET_ID)
    ap.add_argument("--output-dir", type=Path, default=REPO_ROOT / "data" / "sheets_cmm")
    ap.add_argument("--credentials", type=Path, default=DEFAULT_SA)
    args = ap.parse_args(argv)

    if not args.credentials.exists():
        print(
            f"  CANNOT EXPORT — service-account key not found at {args.credentials}.\n"
            "  Point --credentials at the culturebot-data-downloader SA key (read access to "
            "the BER-CMM sheet).",
            file=sys.stderr,
        )
        return 1

    m = export(args.spreadsheet_id, args.output_dir, args.credentials)
    print(
        f"\n  exported {len(m['tabs_exported'])} tabs (skipped {len(m['tabs_skipped'])}: "
        f"{', '.join(m['tabs_skipped']) or 'none'}) from '{m['spreadsheet_name']}' "
        f"(modified {m['source_modified_time']}) -> {args.output_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
