"""List a Google Doc's comments, so a publish cannot silently destroy them.

WHY THIS EXISTS. `publish_gdoc.py` replaces the whole body with
`deleteContentRange` + `insertText`, which **destroys every comment on the document**.
The only pre-publish check available was `snapshot_gdoc.py`, which uses the
`documents.readonly` scope and returns body text — comments are invisible to it. So
"the body is identical to what we last published" proved nothing about whether a
collaborator had answered in a comment, which is exactly how the 2026-07-27 answer
arrived.

On 2026-08-05 that gap stopped a publish: the body check passed, and it could not
speak to the thing that mattered.

NOTHING HAD TO BE GRANTED. The Drive API was already enabled for this project and the
service account already had access to the documents. The scope was simply never
requested and no script ever asked. This file is that missing question.

READ-ONLY by construction: `drive.readonly`, and only `comments.list`. It cannot modify
a document, which is the point — a safety check that can edit what it inspects is not a
safety check.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

DEFAULT_SA = Path.home() / (
    "Documents/VIMSS/ontology/KG-Hub/KG-Microbe/CultureBotHT/"
    "CultureBotHT/credentials/service_account.json"
)
#: Comments live in the DRIVE api, not the Docs api. That is the whole reason the old
#: `documents.readonly` snapshot could never see them.
SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]


def fetch_comments(doc_id: str, credentials: Path) -> list[dict]:
    """Every comment on the document, resolved and unresolved, with replies."""
    creds = service_account.Credentials.from_service_account_file(
        str(credentials), scopes=SCOPES
    )
    drive = build("drive", "v3", credentials=creds)

    comments: list[dict] = []
    page = None
    while True:
        resp = (
            drive.comments()
            .list(
                fileId=doc_id,
                fields=(
                    "nextPageToken,comments(id,resolved,createdTime,modifiedTime,"
                    "author/displayName,content,quotedFileContent/value,"
                    "replies(author/displayName,content,createdTime))"
                ),
                pageSize=100,
                pageToken=page,
            )
            .execute()
        )
        comments.extend(resp.get("comments", []))
        page = resp.get("nextPageToken")
        if not page:
            break
    return comments


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("doc_id")
    ap.add_argument("--credentials", type=Path, default=DEFAULT_SA)
    ap.add_argument(
        "--fail-on-unresolved",
        action="store_true",
        help=(
            "exit 1 if any UNRESOLVED comment exists — use before publishing, since "
            "publishing destroys them"
        ),
    )
    args = ap.parse_args()

    if not args.credentials.exists():
        print(f"  CANNOT CHECK — service-account key not found at {args.credentials}.")
        print("  This is NOT 'no comments'. Publishing now would be unverified.")
        return 1

    try:
        comments = fetch_comments(args.doc_id, args.credentials)
    except HttpError as exc:
        print(f"  CANNOT CHECK — Drive API error: {str(exc)[:200]}")
        print("  This is NOT 'no comments'. Publishing now would be unverified.")
        return 1

    unresolved = [c for c in comments if not c.get("resolved")]
    print(f"  {len(comments)} comment(s); {len(unresolved)} unresolved.")

    for c in comments:
        state = "OPEN" if not c.get("resolved") else "resolved"
        who = c.get("author", {}).get("displayName", "?")
        quoted = (c.get("quotedFileContent") or {}).get("value", "")
        print(f"    [{state}] {who} — {c.get('content', '')[:100]}")
        if quoted:
            print(f"        on: {quoted[:80]}")
        for r in c.get("replies", []):
            rwho = r.get("author", {}).get("displayName", "?")
            print(f"        reply {rwho}: {r.get('content', '')[:80]}")

    if unresolved and args.fail_on_unresolved:
        print(
            f"\n  ✗ REFUSING TO CALL THIS SAFE: {len(unresolved)} unresolved comment(s).\n"
            "  publish_gdoc replaces the whole body and DESTROYS every comment. Harvest\n"
            "  these into docs/EXPERIMENTALIST_QS_RESOLVED.md first, or resolve them in\n"
            "  the document, then re-run."
        )
        return 1

    if not comments:
        print("  No comments — a publish would destroy nothing.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
