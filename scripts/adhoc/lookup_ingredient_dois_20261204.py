#!/usr/bin/env python3
"""Look up every DOI of the two ingredient tables in Crossref and, when Crossref has none, at doi.org.

Purpose: the citation check of the ingredient-roles table and the original ingredient sheet
         (2026-12-04). It records, per DOI, whether it exists, its title and year, and any
         notice Crossref lists for it (retraction, correction, new version).
Inputs:  the review ledger of corpus 2026-09-19.1 (every DOI of its sources: those the table cites
         and those the review read); the original sheet, data/raw/mp_medium_ingredient_properties_original.csv
         under --data-root (refused unless it matches ORIGINAL_SHA256), for its cited DOIs; and
         two retracted papers as positive controls, looked up first.
Outputs: provenance/deposit/ingredient_citation_updates_2026-12-04/doi_lookups.json. A rerun
         keeps every settled record and retries the rest; a DOI counts as absent only when
         Crossref and doi.org both answer 404. Exits 1 while any DOI is unsettled.
Network: anonymous requests to api.crossref.org and doi.org, with a generic User-Agent and no
         contact address. --limit N looks up at most N DOIs (a canary).
Serves:  the citation updates of the ingredient tables (#1411, #1917). Date: 2026-12-04.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
LEDGER = REPO_ROOT / "provenance/corpus/ingredient_properties/2026-09-19.1/ledger.json"
ORIGINAL = "data/raw/mp_medium_ingredient_properties_original.csv"
ORIGINAL_SHA256 = "2f04e9e8014c1e7891e1344b147f35612aa3b3183a4194c66a6a335b2b223b3c"
OUTPUT = REPO_ROOT / "provenance/deposit/ingredient_citation_updates_2026-12-04/doi_lookups.json"
DOI = re.compile(r"10[.][0-9]{4,9}/[^\s;,]+")
#: Retracted papers whose Crossref records list the retraction: the lookup must report both.
CONTROLS = ("10.1038/nature12968", "10.1016/s0140-6736(97)11096-0")
USER_AGENT = "doi-check/1.0"


def normalise(doi: str) -> str:
    """A DOI as the tables are compared: lower case, without a trailing full stop or bracket."""
    return doi.lower().rstrip(".)")


def cited_dois(text: str) -> list[str]:
    """Every DOI in a citation cell."""
    return [normalise(match) for match in DOI.findall(text or "")]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get(url: str) -> tuple[int | None, Any]:
    """Status and JSON body; retries rate limits, server errors and timeouts, then gives up with None."""
    for attempt in range(4):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=40) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            if error.code in (429, 500, 502, 503, 504):
                time.sleep(3 * (attempt + 1))
                continue
            return error.code, None
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            time.sleep(3 * (attempt + 1))
    return None, None


def settled(record: dict[str, Any]) -> bool:
    """Found in Crossref, or absent from both Crossref and doi.org."""
    return record.get("crossref") == 200 or (record.get("crossref") == 404 and record.get("doi_org") == 404)


def look_up(doi: str) -> dict[str, Any]:
    status, body = get("https://api.crossref.org/works/" + urllib.parse.quote(doi, safe=""))
    record: dict[str, Any] = {"crossref": status, "looked_up_on": datetime.date.today().isoformat()}
    if status == 200 and body:
        work = body["message"]
        record.update(
            title=" ".join(work.get("title") or [])[:300],
            journal=" ".join(work.get("container-title") or [])[:120],
            type=work.get("type"),
            year=((work.get("issued") or {}).get("date-parts") or [[None]])[0][0],
            updated_by=[{k: u.get(k) for k in ("type", "DOI", "source", "label")} for u in work.get("updated-by") or []],
            update_to=[{k: u.get(k) for k in ("type", "DOI", "label")} for u in work.get("update-to") or []],
        )
    else:
        record["doi_org"] = get("https://doi.org/api/handles/" + urllib.parse.quote(doi, safe="/"))[0]
    return record


def table_dois(data_root: Path) -> tuple[list[str], list[str]]:
    """The ledger's source DOIs and the original sheet's cited DOIs, each sorted."""
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    sources = sorted({normalise(s["doi"]) for s in ledger["sources"] if s["doi"]})
    original = data_root / ORIGINAL
    if sha256(original) != ORIGINAL_SHA256:
        raise SystemExit(f"{original} does not match its pin {ORIGINAL_SHA256}")
    text = original.read_text(encoding="utf-8-sig")
    return sources, sorted(set(cited_dois(text)))


def main() -> int:
    parser = argparse.ArgumentParser(description="Look up the ingredient tables' DOIs in Crossref and at doi.org.")
    parser.add_argument("--data-root", type=Path, default=Path(os.environ.get("MGA_DATA_ROOT", REPO_ROOT)))
    parser.add_argument("--limit", type=int, help="look up at most this many DOIs")
    args = parser.parse_args()
    sources, original = table_dois(args.data_root)
    ordered = list(dict.fromkeys([*CONTROLS, *sources, *original]))
    store: dict[str, Any] = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    records: dict[str, Any] = store.setdefault("records", {})
    store.update(
        client=f"anonymous; User-Agent {USER_AGENT}; no contact address",
        controls=list(CONTROLS),
        ledger=LEDGER.relative_to(REPO_ROOT).as_posix(),
        ledger_sha256=sha256(LEDGER),
        original=ORIGINAL,
        original_sha256=ORIGINAL_SHA256,
        rule="absent = Crossref 404 and doi.org 404; any other failure is retried on the next run",
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    done = 0
    for doi in ordered:
        if doi in records and settled(records[doi]):
            continue
        if args.limit is not None and done >= args.limit:
            break
        records[doi] = look_up(doi)
        done += 1
        store["records"] = dict(sorted(records.items()))
        partial = OUTPUT.with_suffix(".json.partial")
        partial.write_text(json.dumps(store, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        partial.replace(OUTPUT)
        time.sleep(0.12)
    unsettled = [d for d in ordered if d not in records or not settled(records[d])]
    print(json.dumps({"dois": len(ordered), "settled": len(ordered) - len(unsettled), "this_run": done,
                      "unsettled": unsettled[:10]}))
    return 1 if unsettled else 0


if __name__ == "__main__":
    sys.exit(main())
