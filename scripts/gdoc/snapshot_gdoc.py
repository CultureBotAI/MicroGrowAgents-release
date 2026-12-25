"""Pull a Google Doc's current body to a local file, for review.

Reviewing a DRAFT instead of the published text misses anything the publish step
mangled — and Drive's export does escape markdown aggressively, so that is a live risk
rather than a theoretical one. Every review in this project therefore reads a snapshot
taken back OUT of Drive.

Until 2026-07-28 that snapshot had to be produced by hand, which is why
`gap:hand_compressed_collaborator_docs_unchecked` recorded that v3.3 "has no snapshot
and cannot be reviewed": the reviewer was pinned to whatever file someone happened to
have saved. With service-account read access this is now one command.

Emits the SHA256 alongside, so a review verdict can be bound to the exact bytes it
reviewed rather than to a filename. A filename says nothing about whether the document
changed after the review passed.

Run::

    just snapshot-gdoc <DOC_ID> <OUT>

Read-only with respect to Drive: fetches, never writes back.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SA = Path.home() / (
    "Documents/VIMSS/ontology/KG-Hub/KG-Microbe/CultureBotHT/"
    "CultureBotHT/credentials/service_account.json"
)
SCOPES = ["https://www.googleapis.com/auth/documents.readonly"]


def body_text(doc: dict) -> str:
    out = []
    for el in doc.get("body", {}).get("content", []):
        para = el.get("paragraph")
        if not para:
            continue
        for run in para.get("elements", []):
            txt = (run.get("textRun") or {}).get("content")
            if txt:
                out.append(txt)
    return "".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("document_id")
    ap.add_argument("output", type=Path)
    ap.add_argument("--credentials", type=Path, default=DEFAULT_SA)
    args = ap.parse_args()

    creds = service_account.Credentials.from_service_account_file(
        str(args.credentials), scopes=SCOPES
    )
    service = build("docs", "v1", credentials=creds)

    try:
        doc = service.documents().get(documentId=args.document_id).execute()
    except HttpError as e:
        if e.resp.status == 403:
            print(
                f"403 — the service account cannot read this document.\n"
                f"  Credentials authenticated (that would be a 401), so this is a SHARING\n"
                f"  problem. Grant at least Viewer to:\n    {creds.service_account_email}",
                file=sys.stderr,
            )
            return 2
        raise

    text = body_text(doc)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    digest = hashlib.sha256(text.encode()).hexdigest()

    header = (
        f"<!--\nSNAPSHOT of the PUBLISHED Google Doc, taken {stamp}.\n\n"
        f"Source: https://docs.google.com/document/d/{args.document_id}/edit\n"
        f"Title:  {doc.get('title', '<untitled>')}\n"
        f"sha256(body): {digest}\n\n"
        "This is the text as it exists in the document a reader will open, pulled back\n"
        "out of Drive rather than copied from whatever was uploaded. A review of the\n"
        "draft would not catch anything the publish step mangled.\n\n"
        "Do not edit. Regenerate with `just snapshot-gdoc`.\n-->\n\n"
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(header + text)

    print(f"  title  : {doc.get('title', '<untitled>')}")
    print(f"  body   : {len(text)} chars")
    print(f"  sha256 : {digest}")
    print(f"  -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
