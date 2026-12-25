"""Verify the bench-correspondence snapshots are safe in the durable Drive folder.

The primary record of the bench's answers is research data and does NOT live in this
software repo (see docs/BENCH_CORRESPONDENCE_RECOVERY.md). It lives in a Google Drive
folder that a human uploads into — a service account cannot own files in a My Drive
folder (no storage quota). This tool is the SA's half: it can READ the folder, so it
confirms that every local harvest-source snapshot has a byte-identical copy in Drive.

For each local `outputs/gdoc_backups/*HARVEST_SOURCE*` file it finds the same-named file
in the folder, downloads it, and compares SHA256. Exit 1 if any is missing or differs —
so "the source is backed up" is checked, not assumed. On a fresh checkout the local
snapshots are absent (outputs/ is gitignored) and there is nothing to cross-check; that
is reported, not treated as success hiding a gap.

The folder id below is a configuration POINTER (like the Drive ids in download.yaml), not
research data.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
LOCAL_DIR = REPO_ROOT / "outputs" / "gdoc_backups"
# The durable, human-uploaded folder. Shared with the culturebot-data-downloader SA as
# a reader; a human uploads the snapshots because the SA has no My-Drive storage quota.
BENCH_DRIVE_FOLDER_ID = "withheld-1602-04-not-public"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def local_sources(local_dir: Path) -> dict[str, str]:
    """Map each local harvest-source snapshot name -> its SHA256."""
    return {
        p.name: sha256(p.read_bytes())
        for p in sorted(local_dir.glob("*HARVEST_SOURCE*"))
        if p.is_file()
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--folder-id", default=BENCH_DRIVE_FOLDER_ID)
    ap.add_argument("--credentials", type=Path, default=None)
    args = ap.parse_args()

    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaIoBaseDownload

    from snapshot_gdoc import DEFAULT_SA

    # Always authenticate and list the folder FIRST — even with no local snapshots to
    # cross-check. Returning success without looking would make the fresh-machine case, a
    # bad credential, an unreachable folder, and the loss of every durable copy all look
    # identical to "verified".
    creds = service_account.Credentials.from_service_account_file(
        str(args.credentials or DEFAULT_SA),
        scopes=["https://www.googleapis.com/auth/drive.readonly"],
    )
    drive = build("drive", "v3", credentials=creds)
    listing = (
        drive.files()
        .list(
            q=f"'{args.folder_id}' in parents and trashed=false",
            fields="files(id,name)",
            supportsAllDrives=True,
            includeItemsFromAllDrives=True,
        )
        .execute()
        .get("files", [])
    )
    by_name = {f["name"]: f["id"] for f in listing}

    expected = local_sources(LOCAL_DIR)
    if not expected:
        # Nothing local to byte-compare (e.g. a fresh checkout). Confirm the durable folder
        # is at least non-empty rather than reporting a blind success.
        durable = [n for n in by_name if "HARVEST_SOURCE" in n]
        print(
            f"  no local *HARVEST_SOURCE* snapshots to byte-compare; the Drive folder holds "
            f"{len(durable)} harvest-source file(s)."
        )
        if not durable:
            print(
                "  FAIL: no durable harvest-source snapshots in the folder either — "
                "recoverability is NOT established.",
                file=sys.stderr,
            )
            return 1
        return 0

    missing: list[str] = []
    mismatch: list[str] = []
    ok: list[str] = []
    for name, local_hash in expected.items():
        fid = by_name.get(name)
        if not fid:
            missing.append(name)
            continue
        buf = io.BytesIO()
        dl = MediaIoBaseDownload(buf, drive.files().get_media(fileId=fid, supportsAllDrives=True))
        done = False
        while not done:
            _, done = dl.next_chunk()
        (ok if sha256(buf.getvalue()) == local_hash else mismatch).append(name)

    for name in ok:
        print(f"  OK        {name}")
    for name in mismatch:
        print(f"  MISMATCH  {name} — Drive copy differs from local", file=sys.stderr)
    for name in missing:
        print(f"  MISSING   {name} — upload it to the Drive folder", file=sys.stderr)

    print(
        f"\n  {len(ok)} verified · {len(mismatch)} mismatch · {len(missing)} missing "
        f"(of {len(expected)} local snapshot(s))"
    )
    return 0 if not missing and not mismatch else 1


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(main())
