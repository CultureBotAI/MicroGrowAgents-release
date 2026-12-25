#!/usr/bin/env python3
"""Report where every `gdrive:` id in the download manifests actually lives.

Issue #132: two of the eight files in `download.yaml` sat on a personal My Drive while
everything else was on the `microgrowagents_drive` shared drive. That split is invisible
from the manifests — a `gdrive:` id looks identical either way.

WHY IT MATTERED, corrected 2026-08-03. This originally said the split explained #18's
404s: a collaborator with shared-drive membership getting 21 of 23 files and failing on
exactly two. **That diagnosis is not supported.** Checked after the relocation: 20 of the
23 manifest files, including both of these, are readable by ANYONE WITH THE LINK, so a
404 on them cannot have been a permissions failure. Only three files require real access
(kg_microbe_core_2026-01-24, the DeepWalk embedding, mp_medium_ingredient_properties.csv)
and all three were already on the shared drive. The cause of #18's 404s is still unknown.

What DOES justify the relocation, and still holds: a personal My Drive is one individual's
account. It does not survive them leaving, its sharing is per-file rather than governed by
drive membership, and nothing in the repo made the dependency visible. Two
manuscript-supporting inputs rested on it. That is a durability argument, not a
diagnosis.

So this reports the split, and `--require-shared` turns it into a check.

CONTENT PINS. `EXPECTED_MD5` records Drive's own md5 for the two files as they were BEFORE
being relocated. A Drive move preserves both the file id and the content, so after the move
the ids should be unchanged and these hashes should still match — which is what makes the
relocation verifiable rather than merely asserted. A changed id means the file was COPIED
rather than moved, and then two copies exist and can diverge; that is reported explicitly.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SA_PATH = Path.home() / (
    "Documents/VIMSS/ontology/KG-Hub/KG-Microbe/CultureBotHT/"
    "CultureBotHT/credentials/service_account.json"
)

#: The shared drive the project data is supposed to live on.
SHARED_DRIVE_ID = "withheld-1602-01-not-public"
SHARED_DRIVE_NAME = "microgrowagents_drive"

#: Drive md5 of the two #132 files, recorded 2026-08-03 while they were still on a personal
#: My Drive. A move preserves content, so these must still match afterwards.
EXPECTED_MD5 = {
    "withheld-1602-17-not-public": ("mediadive.tar.gz",
                                          "c0d31bf5529fbaf8937a48a1886f6b28"),
    "withheld-1602-09-not-public": ("ingredient_concentrations.tsv",
                                          "1747caf8044c011826a404c27a8c1fe6"),
}

MANIFESTS = ("download.yaml", "download_ber_cmm_am1.yaml")


def manifest_ids(name: str) -> list[str]:
    path = REPO / name
    if not path.exists():
        return []
    return re.findall(r"gdrive:([A-Za-z0-9_-]{20,})", path.read_text())


def drive_client():
    """None if credentials are absent, so a fresh clone reports rather than crashes."""
    if not SA_PATH.exists():
        return None
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    creds = service_account.Credentials.from_service_account_file(
        str(SA_PATH), scopes=["https://www.googleapis.com/auth/drive.readonly"])
    return build("drive", "v3", credentials=creds)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--require-shared", action="store_true",
                    help="exit 1 if any manifest file is NOT on the shared drive (#132)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args()

    drive = drive_client()
    if drive is None:
        print(f"Drive credentials not found at {SA_PATH} — cannot check. "
              "This is expected on a machine without them.")
        return 0

    rows, personal, drifted, moved_by_copy = [], [], [], []
    for man in MANIFESTS:
        for fid in manifest_ids(man):
            try:
                md = drive.files().get(
                    fileId=fid, fields="name,driveId,size,md5Checksum",
                    supportsAllDrives=True).execute()
            except Exception as exc:  # noqa: BLE001 — report, never abort the sweep
                rows.append({"manifest": man, "id": fid, "name": "<unreadable>",
                             "location": f"ERROR {type(exc).__name__}"})
                continue
            shared = md.get("driveId") == SHARED_DRIVE_ID
            row = {"manifest": man, "id": fid, "name": md.get("name"),
                   "location": SHARED_DRIVE_NAME if shared else "PERSONAL My Drive",
                   "md5": md.get("md5Checksum")}
            rows.append(row)
            if not shared:
                personal.append(row)
            if fid in EXPECTED_MD5 and md.get("md5Checksum") != EXPECTED_MD5[fid][1]:
                drifted.append(row)

    # A relocated-by-copy file leaves its original id pointing at the personal copy.
    for fid, (name, _) in EXPECTED_MD5.items():
        if fid not in {r["id"] for r in rows}:
            moved_by_copy.append(name)

    if args.json:
        print(json.dumps({"rows": rows, "personal": personal, "drifted": drifted}, indent=2))
    else:
        print(f"{len(rows)} gdrive ids across {len(MANIFESTS)} manifests\n")
        for r in rows:
            flag = "  " if r["location"] == SHARED_DRIVE_NAME else "!!"
            print(f"  {flag} {(r['name'] or '?')[:44]:46} {r['location']}")
        print()

    if drifted:
        for r in drifted:
            print(f"  CONTENT CHANGED: {r['name']} md5 {r['md5']} != recorded "
                  f"{EXPECTED_MD5[r['id']][1]}")
        print("  A move preserves content. A changed hash means the file was replaced.")
        return 1

    if moved_by_copy:
        print(f"  Manifest no longer references: {moved_by_copy}. If these were COPIED "
              "rather than moved, update download.yaml to the new ids and delete the "
              "originals — two copies with no checksum will diverge.")

    if personal:
        print(f"  {len(personal)} file(s) are NOT on {SHARED_DRIVE_NAME} (issue #132). "
              "Shared-drive membership does not grant these.")
        return 1 if args.require_shared else 0

    print(f"  Every manifest file is on {SHARED_DRIVE_NAME}; "
          "shared-drive membership grants all of them.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
