"""Replace a Google Doc's entire body from a local file, in place.

Why this exists: the claude.ai Drive connector can CREATE documents but not UPDATE
them, so every revision of the gaps and open-requests documents has had to be a NEW
doc. That produced nine superseded copies in two days and a standing risk that a
collaborator opens the wrong one. This script edits in place, so a version keeps its
URL and its comment threads.

That last point is the one that matters most. Comment threads are anchored to a
document, not to its text: replacing the body preserves them, whereas creating a new
document loses them. The wet-lab operator's answers live in comment threads on an
earlier document, and were nearly lost that way once already.

Auth: the CultureBot service account, shared with proposal-wizard. The SA must have
EDITOR access on the target document — a 403 means it was never shared, not that the
credentials are wrong (bad credentials give 401).

LBNL caveat: Workspace docs owned by an lbl.gov account block `replaceAllText` via
the Docs API. This script never uses it — it deletes the body range and inserts, which
is the path that works there.

Run::

    just publish-gdoc <DOC_ID> <FILE>          # replace body, after backing it up
    just publish-gdoc <DOC_ID> <FILE> --dry-run

Always writes a timestamped backup of the previous body to outputs/gdoc_backups/
before mutating. A document body is not recoverable from this script once replaced,
so the backup is not optional.
"""

from __future__ import annotations

import argparse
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
BACKUP_DIR = REPO_ROOT / "outputs" / "gdoc_backups"
SCOPES = ["https://www.googleapis.com/auth/documents"]


def doc_body(doc: dict) -> dict:
    """The body to operate on, whichever shape the API returned.

    With includeTabsContent=True the body moves to tabs[0].documentTab.body and the
    top-level `body` is absent. Reading the old location then yields an EMPTY document:
    the backup would be empty, body_end_index() would return 1, no delete request would
    be emitted, and the new text would be PREPENDED to content that was never removed —
    a silent half-publish that reports success. Caught by a dry run showing
    "current: 0 chars" for a document known to hold 45k.
    """
    if doc.get("body"):
        return doc["body"]
    tabs = doc.get("tabs") or []
    if tabs:
        return (tabs[0].get("documentTab") or {}).get("body") or {}
    return {}


def body_text(doc: dict) -> str:
    """Flatten the document body to plain text."""
    out = []
    for el in doc_body(doc).get("content", []):
        para = el.get("paragraph")
        if not para:
            continue
        for run in para.get("elements", []):
            txt = (run.get("textRun") or {}).get("content")
            if txt:
                out.append(txt)
    return "".join(out)


def unbackupable_content(doc: dict) -> list[str]:
    """Body elements a plain-text backup would silently lose.

    body_text() walks only paragraph textRuns. The delete at publish time removes the
    ENTIRE body range — tables, inline images, section breaks and all — so publishing
    over a document containing any of them destroys content that the "backup" never
    held. The docstring's promise that the backup is not optional is only true for
    plain paragraphs, so anything else is refused rather than quietly flattened.
    """
    kinds = []
    for i, el in enumerate(doc_body(doc).get("content", [])):
        for key in ("table", "tableOfContents", "sectionBreak"):
            if key not in el:
                continue
            # EVERY Google Doc opens with a structural sectionBreak at element 0 — it is
            # the default section, not content, and it is not inside the delete range
            # (which starts at index 1). Flagging it would refuse every publish, and a
            # guard that always fires gets disabled rather than heeded. Only a LATER
            # section break represents real multi-section formatting that would be lost.
            if key == "sectionBreak" and i == 0:
                continue
            kinds.append(key)
        for run in (el.get("paragraph") or {}).get("elements", []):
            for key in ("inlineObjectElement", "footnoteReference", "equation"):
                if key in run:
                    kinds.append(key)
    return sorted(set(kinds))


def body_end_index(doc: dict) -> int:
    """Last valid index of the body's content."""
    content = doc_body(doc).get("content", [])
    return content[-1].get("endIndex", 1) if content else 1


def unresolved_comments(document_id: str, credentials: Path) -> list[dict] | None:
    """Unresolved comments on the document, or None if they could not be read.

    Comments live in the DRIVE api, so the Docs-scoped client used for publishing cannot
    see them at all. That is not a detail: the body-wide delete DESTROYS every comment,
    and the pre-publish backup is body text, so a comment is lost with no trace in the
    thing we call the backup. On 2026-08-04 five bench answers survived that only by
    accident of method.

    Returns None rather than [] when the read FAILS. The distinction matters -- "no
    comments" and "could not look" must not both present as safe.
    """
    try:
        creds = service_account.Credentials.from_service_account_file(
            str(credentials), scopes=["https://www.googleapis.com/auth/drive.readonly"]
        )
        drive = build("drive", "v3", credentials=creds)
        out, page = [], None
        while True:
            resp = (
                drive.comments()
                .list(
                    fileId=document_id,
                    fields="nextPageToken,comments(id,resolved,author/displayName,content)",
                    pageSize=100,
                    pageToken=page,
                )
                .execute()
            )
            out.extend(resp.get("comments", []))
            page = resp.get("nextPageToken")
            if not page:
                break
        return [c for c in out if not c.get("resolved")]
    except Exception:
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("document_id")
    ap.add_argument("source", type=Path, help="Local file whose text becomes the new body")
    ap.add_argument("--credentials", type=Path, default=DEFAULT_SA)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "--allow-content-loss",
        action="store_true",
        help="Publish even though the document contains tables, images or "
        "other content a plain-text backup cannot capture and the "
        "body-wide delete will destroy. Export the document manually "
        "first.",
    )
    ap.add_argument(
        "--allow-comment-loss",
        action="store_true",
        help="Publish even though the document has UNRESOLVED comments, which "
        "the body-wide delete destroys. Harvest them first.",
    )
    ap.add_argument(
        "--no-backup",
        action="store_true",
        help="Skip the pre-edit backup. Not recommended; the old body is "
        "unrecoverable from here once replaced.",
    )
    ap.add_argument(
        "--allow-unreconciled",
        action="store_true",
        help="Publish even though the LIVE body has lines recorded in neither "
        "the new body nor the tracked bench docs. Those lines are about to "
        "be destroyed; harvest them first. This is how C5 was nearly lost.",
    )
    args = ap.parse_args()

    if not args.source.exists():
        print(f"source not found: {args.source}", file=sys.stderr)
        return 1
    # Normalise line endings up front. Docs stores \n, so a CRLF source would round-trip
    # as \n and the post-write verification below would report a mismatch on EVERY
    # publish — after the document had already been replaced.
    new_text = args.source.read_text().replace("\r\n", "\n").replace("\r", "\n")
    if not new_text.strip():
        print(
            f"REFUSING: {args.source} is empty. Publishing it would delete the "
            "document's entire body and replace it with nothing — and the API rejects "
            "an empty insertText, so the document would be left EMPTIED rather than "
            "replaced.",
            file=sys.stderr,
        )
        return 1

    creds = service_account.Credentials.from_service_account_file(
        str(args.credentials), scopes=SCOPES
    )
    service = build("docs", "v1", credentials=creds)

    try:
        doc = (
            service.documents().get(documentId=args.document_id, includeTabsContent=True).execute()
        )
    except HttpError as e:
        if e.resp.status == 403:
            # Distinguish the two failures that look alike from the outside.
            print(
                f"403 — the service account cannot reach this document.\n"
                f"  Credentials authenticated fine (that would be a 401), so this is a\n"
                f"  SHARING problem, not a credentials problem.\n\n"
                f"  Grant Editor access to:\n    {creds.service_account_email}\n\n"
                f"  on https://docs.google.com/document/d/{args.document_id}/edit",
                file=sys.stderr,
            )
            return 2
        raise

    title = doc.get("title", "<untitled>")

    # A tabbed document returns only the first tab in `body`, and the delete/insert
    # below carries no tabId — so publishing over one would replace tab 1, back up
    # tab 1, and VERIFY tab 1, reporting success while the other tabs were untouched
    # and unrecorded. Refuse instead of half-publishing.
    tabs = doc.get("tabs") or []
    if len(tabs) > 1:
        print(
            f"REFUSING: this document has {len(tabs)} tabs. This script reads, replaces "
            "and verifies only the first tab's body, so it would report success having "
            "left the others untouched — and the backup would not contain them either. "
            "Tab-aware publishing is not implemented.",
            file=sys.stderr,
        )
        return 3

    lost = unbackupable_content(doc)
    if lost and not args.allow_content_loss:
        print(
            f"REFUSING: the document contains {', '.join(lost)}, which a plain-text "
            "backup cannot capture and which the body-wide delete WOULD destroy.\n"
            "  The backup would look complete and would not be. Export the document "
            "manually first, then re-run with --allow-content-loss if you accept "
            "losing that content.",
            file=sys.stderr,
        )
        return 4

    # Comments are destroyed by the body-wide delete and are invisible to the backup.
    # Checked HERE rather than left to a separate command: a safety step someone must
    # remember to run is a habit, not a mechanism, and this one guards a collaborator's
    # words.
    pending = unresolved_comments(args.document_id, args.credentials)
    if pending is None and not args.allow_comment_loss:
        print(
            "REFUSING: could not read the document's comments, so it is UNKNOWN whether "
            "publishing would destroy any.\n"
            "  That is not the same as 'there are none'. Check with "
            "`just check-gdoc-comments <DOC_ID>`, or re-run with --allow-comment-loss.",
            file=sys.stderr,
        )
        return 5
    if pending and not args.allow_comment_loss:
        print(
            f"REFUSING: the document has {len(pending)} UNRESOLVED comment(s), which the "
            "body-wide delete WOULD destroy and the plain-text backup does NOT capture.",
            file=sys.stderr,
        )
        for c in pending[:5]:
            who = c.get("author", {}).get("displayName", "?")
            print(f"    [{who}] {c.get('content', '')[:90]}", file=sys.stderr)
        print(
            "  Harvest these into docs/EXPERIMENTALIST_QS_RESOLVED.md or resolve them in "
            "the document, then re-run. --allow-comment-loss overrides.",
            file=sys.stderr,
        )
        return 6

    old = body_text(doc)
    end = body_end_index(doc)

    print(f"  document : {title}")
    print(f"  current  : {len(old)} chars")
    print(f"  new      : {len(new_text)} chars")

    # The BODY half of the harvest guard. Comments are checked above; this catches the
    # other channel a collaborator's answer arrives in — typed inline in the body — which
    # is exactly how C5 was nearly lost on 2026-08-03. Refuse if any substantive live-body
    # line is recorded in neither the new body nor the tracked bench docs.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from reconcile_harvest import check_body, last_published_path

    prior_lp = last_published_path(args.document_id)
    prior_body = prior_lp.read_text() if prior_lp.exists() else ""
    unreconciled = check_body(old, new_text, prior_body)
    if unreconciled and not args.allow_unreconciled:
        print(
            f"REFUSING: {len(unreconciled)} LIVE-body line(s) are recorded in neither the "
            "new body nor docs/EXPERIMENTALIST_QS_RESOLVED.md / docs/Qs_FOR_EXPERIMENTALISTS.md.\n"
            "  The body-wide delete WOULD destroy them and they are transcribed nowhere.",
            file=sys.stderr,
        )
        for line in unreconciled[:10]:
            print(f"    · {line[:100]}", file=sys.stderr)
        print(
            "  Harvest each into docs/EXPERIMENTALIST_QS_RESOLVED.md, then re-run. "
            "--allow-unreconciled overrides (e.g. reworded boilerplate).",
            file=sys.stderr,
        )
        return 7

    if args.dry_run:
        print("\n  DRY RUN — nothing sent.")
        return 0

    backup_path: Path | None = None
    if not args.no_backup:
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        dest = BACKUP_DIR / f"gdoc_{args.document_id[:12]}_{stamp}.txt"
        dest.write_text(old)
        backup_path = dest
        print(f"  backup   : {dest.relative_to(REPO_ROOT)}")

    # Delete the body, then insert. Deliberately NOT replaceAllText, which LBNL-owned
    # Workspace docs silently block. endIndex-1 because the final newline of the body
    # cannot be deleted.
    requests = []
    if end - 1 > 1:
        requests.append({"deleteContentRange": {"range": {"startIndex": 1, "endIndex": end - 1}}})
    requests.append({"insertText": {"location": {"index": 1}, "text": new_text}})

    # Bind the write to the revision we READ and reconciled. If the collaborator edits the
    # document between our read and this write — typing an answer we never checked and that
    # the backup does not hold — the API rejects the batchUpdate instead of silently
    # overwriting it. requiredRevisionId closes that read/write race.
    write_control = {}
    revision_id = doc.get("revisionId")
    if revision_id:
        write_control = {"writeControl": {"requiredRevisionId": revision_id}}

    try:
        service.documents().batchUpdate(
            documentId=args.document_id, body={"requests": requests, **write_control}
        ).execute()
    except HttpError as e:
        # The friendly 403 message above guards only the READ. A service account with
        # VIEWER access passes the read, the backup is written, and the write then fails
        # — which is exactly when the operator most needs to be told what went wrong.
        if e.resp.status == 403:
            print(
                f"403 on WRITE — the service account can READ this document but not "
                f"edit it.\n  Grant EDITOR (not Viewer) to:\n    {creds.service_account_email}\n\n"
                f"  The document was NOT modified.",
                file=sys.stderr,
            )
            return 2
        if e.resp.status in (400, 409) and revision_id:
            print(
                "REFUSING: the document changed between our read and this write "
                "(requiredRevisionId rejected).\n  Someone may have edited it — including a "
                "new inline answer we have NOT checked. The document was NOT modified.\n"
                "  Re-run: snapshot again, harvest anything new, then publish.",
                file=sys.stderr,
            )
            return 8
        print(
            f"batchUpdate failed ({e.resp.status}). The document may be partially "
            f"modified — compare against the backup above before re-running.",
            file=sys.stderr,
        )
        raise

    check = service.documents().get(documentId=args.document_id).execute()
    got = body_text(check)
    # Compare on stripped text: the API normalises the trailing newline.
    ok = got.strip() == new_text.strip()
    print(f"  verified : {'yes' if ok else 'NO — re-fetch differs from what was sent'}")
    if ok:
        # Record what WE just published so the next reconciliation does not mistake our own
        # template prose for an un-harvested answer. Local-only, like the backups.
        prior_lp.parent.mkdir(parents=True, exist_ok=True)
        prior_lp.write_text(new_text)
    if not ok:
        # The document is ALREADY replaced at this point. Saying only "differs" leaves
        # the operator holding a mutated document and no stated way back.
        print(f"             sent {len(new_text)} chars, doc now has {len(got)}", file=sys.stderr)
        if backup_path:
            print(
                f"\n  The document HAS been modified and the result does not match what "
                f"was sent.\n  To restore the previous body:\n"
                f"    just publish-gdoc {args.document_id} "
                f"{backup_path.relative_to(REPO_ROOT)}\n"
                f"  Inspect the document before doing so — a partial write is possible.",
                file=sys.stderr,
            )
        else:
            print(
                "\n  The document HAS been modified and --no-backup was used, so there "
                "is NO copy of the previous body. Recover from the document's own "
                "version history in Drive (File -> Version history).",
                file=sys.stderr,
            )
        return 1
    print(f"\n-> https://docs.google.com/document/d/{args.document_id}/edit")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
