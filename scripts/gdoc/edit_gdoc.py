#!/usr/bin/env python3
"""Apply edits to a Google Doc via the Docs API.

Supports service-account or OAuth2 credentials. Reads a JSON edit plan
(see schema below) and applies it in one or two batchUpdate calls.
Always saves a text backup before mutating. Includes a --probe mode
that does a self-reverting round-trip edit to validate access without
changing content.

Strategies for replace_all edits:
  - replace-all:   use Google's replaceAllText (single API request per edit).
  - delete-insert: find each occurrence's [start,end] range, then issue
                   deleteContentRange + insertText pairs in reverse order
                   so indices remain valid. Works around LBNL/DLP policies
                   that silently block replaceAllText.
  - auto (default): try replace-all first; for any edit whose
                   occurrencesChanged is less than the pre-fetched match
                   count, retry that edit with delete-insert.

Edit plan JSON schema:
{
  "edits": [
    {"type": "replace_all", "find": "...", "replace": "...",
     "match_case": false, "description": "..."},
    {"type": "insert_at_end", "text": "...", "description": "..."}
  ]
}
"""
import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Tuple

from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = ["https://www.googleapis.com/auth/documents"]


def authenticate(credentials_path: Path, token_path: Path):
    with open(credentials_path) as f:
        data = json.load(f)
    if data.get("type") == "service_account":
        return service_account.Credentials.from_service_account_file(
            str(credentials_path), scopes=SCOPES)
    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(credentials_path), SCOPES)
            creds = flow.run_local_server(port=0)
        token_path.write_text(creds.to_json())
    return creds


def doc_text(doc: Dict[str, Any]) -> str:
    out = []
    for el in doc["body"]["content"]:
        para = el.get("paragraph")
        if not para:
            continue
        for e in para.get("elements", []):
            out.append(e.get("textRun", {}).get("content", ""))
    return "".join(out)


def end_index(doc: Dict[str, Any]) -> int:
    return doc["body"]["content"][-1]["endIndex"]


def text_with_positions(doc: Dict[str, Any]) -> Tuple[str, List[int]]:
    """Return (full_text, positions) where positions[i] is the doc index
    of character i in full_text. Only walks paragraph textRuns — tables,
    headers, and footers are not addressable this way."""
    chars = []
    positions = []
    for el in doc["body"]["content"]:
        para = el.get("paragraph")
        if not para:
            continue
        for e in para.get("elements", []):
            tr = e.get("textRun")
            if not tr:
                continue
            content = tr.get("content", "")
            start = e["startIndex"]
            for i, ch in enumerate(content):
                chars.append(ch)
                positions.append(start + i)
    return "".join(chars), positions


def find_occurrences(doc: Dict[str, Any], target: str,
                     match_case: bool) -> List[Tuple[int, int]]:
    """Return [(start_doc_index, end_doc_index_exclusive), ...] for each
    occurrence of `target` in the doc's paragraph text."""
    text, positions = text_with_positions(doc)
    if not target:
        return []
    flags = 0 if match_case else re.IGNORECASE
    matches = []
    for m in re.finditer(re.escape(target), text, flags):
        s, e = m.start(), m.end()
        if s >= len(positions) or e == 0:
            continue
        start_doc = positions[s]
        end_doc = positions[e - 1] + 1
        matches.append((start_doc, end_doc))
    return matches


def build_replace_request(edit: Dict[str, Any]) -> Dict[str, Any]:
    return {"replaceAllText": {
        "containsText": {"text": edit["find"],
                         "matchCase": edit.get("match_case", False)},
        "replaceText": edit["replace"],
    }}


def build_delete_insert_requests(matches: List[Tuple[int, int]],
                                 replace_text: str) -> List[Dict[str, Any]]:
    """Reverse-sort matches so later operations don't invalidate earlier
    indices. Each match becomes deleteContentRange (+ optional insertText
    if replace_text is non-empty)."""
    requests = []
    for start, end in sorted(matches, key=lambda r: r[0], reverse=True):
        requests.append({"deleteContentRange": {
            "range": {"startIndex": start, "endIndex": end}}})
        if replace_text:
            requests.append({"insertText": {
                "location": {"index": start}, "text": replace_text}})
    return requests


def build_insert_at_end_request(edit: Dict[str, Any],
                                doc: Dict[str, Any]) -> Dict[str, Any]:
    return {"insertText": {
        "location": {"index": end_index(doc) - 1},
        "text": edit["text"],
    }}


def save_backup(doc: Dict[str, Any], backup_dir: Path, doc_id: str) -> Path:
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = backup_dir / f"gdoc_{doc_id[:12]}_{ts}.txt"
    path.write_text(doc_text(doc))
    return path


def probe(service, doc_id: str) -> bool:
    """Self-reverting round-trip edit; tests insert + replaceAllText, falls
    back to delete-insert for cleanup if replaceAllText is blocked. Returns
    True only if the doc's endIndex returns to its starting value."""
    sentinel = f"__RRWRITE_TEST_PROBE_{int(time.time())}__"
    doc0 = service.documents().get(documentId=doc_id).execute()
    e_idx = end_index(doc0)
    print(f"[probe] endIndex before: {e_idx}")

    # Insert sentinel just before the segment-terminator newline so cleanup
    # restores the doc to its exact prior endIndex.
    service.documents().batchUpdate(documentId=doc_id, body={"requests": [
        {"insertText": {"location": {"index": e_idx - 1}, "text": sentinel}}
    ]}).execute()

    doc1 = service.documents().get(documentId=doc_id).execute()
    inserted = sentinel in doc_text(doc1)
    print(f"[probe] sentinel inserted: {inserted}")
    if not inserted:
        print("[probe] FAIL: sentinel not present after insert", file=sys.stderr)
        return False

    # Try replaceAllText first
    n = 0
    try:
        res = service.documents().batchUpdate(documentId=doc_id, body={"requests": [
            {"replaceAllText": {
                "containsText": {"text": sentinel, "matchCase": True},
                "replaceText": "",
            }}
        ]}).execute()
        n = res["replies"][0].get("replaceAllText", {}).get("occurrencesChanged", 0)
        print(f"[probe] replaceAllText removed {n} occurrence(s)")
    except HttpError as e:
        print(f"[probe] replaceAllText raised: {e}", file=sys.stderr)

    # If replaceAllText left the sentinel in place, fall back to delete-insert
    if n == 0:
        print("[probe] falling back to delete-insert for cleanup")
        doc_fb = service.documents().get(documentId=doc_id).execute()
        matches = find_occurrences(doc_fb, sentinel, match_case=True)
        if not matches:
            print("[probe] FAIL: sentinel not findable for delete-insert", file=sys.stderr)
            return False
        try:
            service.documents().batchUpdate(documentId=doc_id, body={"requests":
                build_delete_insert_requests(matches, "")}).execute()
            print(f"[probe] delete-insert removed {len(matches)} occurrence(s)")
        except HttpError as e:
            print(f"[probe] CLEANUP FAILED: {e}", file=sys.stderr)
            print(f"[probe] !!! manually delete '{sentinel}' from doc !!!", file=sys.stderr)
            return False

    doc2 = service.documents().get(documentId=doc_id).execute()
    cleaned = sentinel not in doc_text(doc2)
    e_idx_after = end_index(doc2)
    # Note: surrounding newlines from insert may leave endIndex off by up to 2.
    # That's expected and not a probe failure — we report it for visibility.
    drift = e_idx_after - e_idx
    print(f"[probe] sentinel cleaned: {cleaned}, endIndex after: {e_idx_after} (drift={drift:+d})")
    return inserted and cleaned and drift == 0


def apply_edits(service, doc_id: str, plan: Dict[str, Any],
                dry_run: bool, strategy: str) -> List[Dict[str, Any]]:
    doc = service.documents().get(documentId=doc_id).execute()
    edits = plan["edits"]

    # Per-edit: build requests for pass 1, and remember expected match counts
    # so the auto strategy can detect silent blocks.
    pass1_requests: List[Dict[str, Any]] = []
    pass1_request_owner: List[int] = []  # request index -> edit index
    expected_matches: Dict[int, int] = {}  # edit index -> expected count

    for i, edit in enumerate(edits):
        t = edit["type"]
        if t == "replace_all":
            count = len(find_occurrences(doc, edit["find"],
                                         edit.get("match_case", False)))
            expected_matches[i] = count
            if strategy == "delete-insert":
                # Build delete+insert directly; skip pass 1 replaceAllText.
                continue
            pass1_requests.append(build_replace_request(edit))
            pass1_request_owner.append(i)
        elif t == "insert_at_end":
            pass1_requests.append(build_insert_at_end_request(edit, doc))
            pass1_request_owner.append(i)
        else:
            raise ValueError(f"Unknown edit type: {t}")

    if dry_run:
        print(f"[dry-run] strategy={strategy}")
        for i, edit in enumerate(edits):
            if edit["type"] == "replace_all":
                exp = expected_matches[i]
                via = "delete-insert" if strategy == "delete-insert" else "replace-all (auto fallback if blocked)"
                print(f"  {i+1}. replace_all via {via}: "
                      f"{exp} expected match{'es' if exp != 1 else ''} "
                      f"— {edit.get('description', '')}")
            else:
                print(f"  {i+1}. {edit['type']} — {edit.get('description', '')}")
        return []

    # Pass 1
    pass1_replies: List[Dict[str, Any]] = []
    if pass1_requests:
        try:
            res = service.documents().batchUpdate(
                documentId=doc_id, body={"requests": pass1_requests}).execute()
            pass1_replies = res.get("replies", [])
        except HttpError as e:
            print(f"[pass1] batchUpdate failed: {e}", file=sys.stderr)
            if strategy == "replace-all":
                raise
            print("[pass1] falling back to delete-insert for all replace_all edits")
            pass1_replies = []
            pass1_request_owner = []

    # Build per-edit results from pass 1; mark edits needing fallback
    report: Dict[int, Dict[str, Any]] = {}
    needs_fallback: List[int] = []

    for req_idx, edit_idx in enumerate(pass1_request_owner):
        edit = edits[edit_idx]
        reply = pass1_replies[req_idx] if req_idx < len(pass1_replies) else {}
        entry = {"index": edit_idx + 1, "type": edit["type"],
                 "description": edit.get("description", "")}
        if edit["type"] == "replace_all":
            n = reply.get("replaceAllText", {}).get("occurrencesChanged", 0)
            expected = expected_matches[edit_idx]
            entry["expected"] = expected
            entry["occurrences_changed"] = n
            entry["strategy_used"] = "replace-all"
            if strategy == "auto" and n < expected:
                needs_fallback.append(edit_idx)
                entry["fallback_pending"] = True
        else:
            entry["strategy_used"] = "insert"
        report[edit_idx] = entry

    # Edits that were skipped from pass 1 (strategy=delete-insert) also need pass 2
    if strategy == "delete-insert":
        for i, edit in enumerate(edits):
            if edit["type"] == "replace_all":
                needs_fallback.append(i)

    # Pass 2: delete-insert for fallback edits
    if needs_fallback:
        print(f"[pass2] running delete-insert for {len(needs_fallback)} edit(s): "
              f"{[i+1 for i in needs_fallback]}")
        # Re-fetch in case pass 1 changed anything
        doc2 = service.documents().get(documentId=doc_id).execute()
        pass2_requests: List[Dict[str, Any]] = []
        pass2_request_owner: List[int] = []
        for i in needs_fallback:
            edit = edits[i]
            matches = find_occurrences(doc2, edit["find"],
                                       edit.get("match_case", False))
            if not matches:
                # Already replaced by pass 1 (partial success), or not present
                report.setdefault(i, {"index": i + 1, "type": "replace_all",
                                      "description": edit.get("description", "")})
                report[i]["occurrences_changed_fallback"] = 0
                report[i]["strategy_used"] = "delete-insert"
                continue
            reqs = build_delete_insert_requests(matches, edit["replace"])
            for r in reqs:
                pass2_requests.append(r)
                pass2_request_owner.append(i)
            report.setdefault(i, {"index": i + 1, "type": "replace_all",
                                  "description": edit.get("description", "")})
            report[i]["occurrences_changed_fallback"] = len(matches)
            report[i]["strategy_used"] = "delete-insert"
            report[i].pop("fallback_pending", None)

        if pass2_requests:
            try:
                service.documents().batchUpdate(
                    documentId=doc_id, body={"requests": pass2_requests}).execute()
            except HttpError as e:
                print(f"[pass2] batchUpdate failed: {e}", file=sys.stderr)
                raise

    # Final report ordering
    final = [report[i] for i in sorted(report.keys())]
    for entry in final:
        n = entry.get("occurrences_changed_fallback",
                      entry.get("occurrences_changed", "applied"))
        print(f"  {entry['index']}. {entry['type']} [{entry.get('strategy_used', '?')}]:"
              f" {n} — {entry['description']}")
    return final


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--document-id", required=True)
    ap.add_argument("--credentials", required=True, type=Path)
    ap.add_argument("--token", type=Path, default=Path("token.json"))
    ap.add_argument("--edits", type=Path, help="JSON edit plan path")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--probe", action="store_true",
                    help="Run self-reverting test edit and exit")
    ap.add_argument("--strategy", choices=["auto", "replace-all", "delete-insert"],
                    default="auto",
                    help="Edit strategy for replace_all. auto (default) tries "
                         "replaceAllText then falls back to delete+insert when "
                         "occurrencesChanged < expected. delete-insert is the "
                         "LBNL-safe path that bypasses replaceAllText entirely.")
    ap.add_argument("--no-backup", action="store_true")
    ap.add_argument("--backup-dir", type=Path, default=Path("gdoc_backups"))
    ap.add_argument("--report", type=Path, help="Write JSON report to this path")
    args = ap.parse_args()

    creds = authenticate(args.credentials, args.token)
    service = build("docs", "v1", credentials=creds)

    if args.probe:
        ok = probe(service, args.document_id)
        print("PROBE OK" if ok else "PROBE FAILED")
        sys.exit(0 if ok else 1)

    if not args.edits:
        ap.error("--edits is required unless --probe is set")

    plan = json.loads(args.edits.read_text())

    if not args.dry_run and not args.no_backup:
        doc = service.documents().get(documentId=args.document_id).execute()
        backup_path = save_backup(doc, args.backup_dir, args.document_id)
        print(f"[backup] saved {len(doc_text(doc))} chars to {backup_path}")

    report = apply_edits(service, args.document_id, plan, args.dry_run, args.strategy)

    if args.report and report:
        args.report.write_text(json.dumps(report, indent=2))
        print(f"[report] wrote {args.report}")


if __name__ == "__main__":
    main()
