#!/usr/bin/env python3
"""Check the Drive sharing of every manifest file against the recorded policy (#135).

THE POLICY, decided 2026-09-08
------------------------------
Manifest data files are **intentionally readable by anyone with the link**, with Drive
discovery OFF, so that ``just download`` works for reviewers and collaborators who are not
members of the ``microgrowagents_drive`` shared drive. The rationale and its limits are in
``docs/GETTING_STARTED.md``.

Discovery-off matters: the files are not indexed or searchable, so reaching one requires
knowing its ~33-character id. That is weaker than access control -- the ids are checked
into this repository -- but it is not publication either.

WHY THIS IS A SCRIPT AND NOT A SENTENCE
---------------------------------------
#135 found the sharing INCONSISTENT under either policy: 20 of 23 files link-readable and
3 not, which breaks ``just download`` for a non-member no matter which reading was
intended. A policy written only in prose drifts the same way, silently, one file at a
time. This makes it checkable.

It is READ-ONLY. It never changes a permission -- granting access to other people's data
is an owner action, deliberately not automated here.

USAGE
-----
    python scripts/audit_manifest_sharing.py            # report
    python scripts/audit_manifest_sharing.py --check    # exit 1 on confirmed deviations
    python scripts/audit_manifest_sharing.py --check --require-complete  # deposit checkpoint

With --check, an incomplete audit exits 2, including when confirmed deviations were
also found. Failed lookups leave sharing unknown; they do not establish policy drift.
Without --check, both conditions are reported without a failing exit status.

Absent credentials it reports and exits 0, so a fresh clone and CI do not fail on a
capability they do not have. The opt-in --require-complete flag requires --check and
instead exits 2 without credentials, readable manifests or discovered Drive targets.
In that mode, exit 0 requires a nonempty, complete audit matching the policy.
Incomplete audits take precedence over any confirmed deviation (exit 1 only when
the audit is complete).
"""

from __future__ import annotations

import argparse
from http.client import HTTPException
import importlib
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
#: Every download manifest, discovered rather than listed. #135 audited two by name;
#: download_public.yaml and download_gapmind.yaml carry no gdrive: ids TODAY, and naming
#: only two means the day one of them gains an id it goes unchecked in silence.
MANIFEST_GLOB = "download*.yaml"
#: Default only. The absolute path is inherited from check_drive_locations.py, and it is
#: one machine's layout -- so --credentials and MGA_DRIVE_CREDENTIALS override it, and an
#: absent file reports rather than fails.
DEFAULT_SA_PATH = Path.home() / (
    "Documents/VIMSS/ontology/KG-Hub/KG-Microbe/CultureBotHT/"
    "CultureBotHT/credentials/service_account.json"
)
SA_PATH = Path(os.environ.get("MGA_DRIVE_CREDENTIALS", DEFAULT_SA_PATH))

#: Files exempt from the link-readable policy, each with the reason it is exempt. Empty
#: today: #135's decision is that every manifest file should be link-readable, and the
#: three that were not have been opened. An entry with a blank reason is REJECTED below --
#: an exemption nobody had to justify is exactly how the 20/3 split accumulated.
EXEMPT: dict[str, str] = {}


def manifests() -> list[Path]:
    """Every download manifest in the repo root, sorted for stable output."""
    return sorted(REPO.glob(MANIFEST_GLOB))


def manifest_ids() -> list[tuple[str, str]]:
    """(manifest, file id) for every gdrive: entry, in manifest order, de-duplicated."""
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    for path in manifests():
        for fid in re.findall(r"gdrive:([A-Za-z0-9_-]{20,})", path.read_text()):
            if fid not in seen:
                seen.add(fid)
                out.append((path.name, fid))
    return out


def drive_client():
    """None when credentials are absent, so a fresh clone reports rather than crashes."""
    if not SA_PATH.exists():
        return None
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    creds = service_account.Credentials.from_service_account_file(
        str(SA_PATH), scopes=["https://www.googleapis.com/auth/drive.readonly"]
    )
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def all_permissions(service, file_id: str) -> list[dict]:
    """Every permission on a file, following nextPageToken to the end.

    permissions().list is PAGINATED and returns 100 per page by default. These files carry
    about nine each, so a single unpaged call happens to be complete -- correct by luck,
    not by construction. A file that accumulated more than a page of grants would drop the
    `anyone` permission off page 2, and this guard would report a false deviation on a
    correctly-shared file, or miss a `discoverable` grant on a wrongly-shared one. Verified
    against the live API with pageSize=1: a nextPageToken really is returned.
    """
    perms: list[dict] = []
    token = None
    while True:
        response = (
            service.permissions()
            .list(
                fileId=file_id,
                supportsAllDrives=True,
                pageSize=100,
                pageToken=token,
                fields="nextPageToken,permissions(type,role,allowFileDiscovery)",
            )
            .execute()
        )
        perms.extend(response.get("permissions", []))
        token = response.get("nextPageToken")
        if not token:
            return perms


def describe(service, file_id: str) -> dict:
    """Name plus the link-sharing facts for one file."""
    meta = service.files().get(fileId=file_id, fields="name", supportsAllDrives=True).execute()
    perms = all_permissions(service, file_id)
    anyone = [p for p in perms if p.get("type") == "anyone"]
    return {
        "name": meta.get("name", "?"),
        "link_readable": bool(anyone),
        # A file that is BOTH link-readable and discoverable is searchable on the open
        # web, which the policy does not permit and which no manifest file has today.
        "discoverable": any(p.get("allowFileDiscovery") for p in anyone),
    }


def _lookup_error_types() -> tuple[type[Exception], ...]:
    """Expected transport/authentication failures, with optional clients imported lazily."""
    errors: tuple[type[Exception], ...] = (OSError, HTTPException)
    for module_name, class_name in (
        ("googleapiclient.errors", "HttpError"),
        ("google.auth.exceptions", "GoogleAuthError"),
        ("httplib2", "HttpLib2Error"),
    ):
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as exc:
            # No Google extra is needed for the documented credential-free report.
            # A broken installed client's missing dependency must still surface.
            if exc.name and (module_name == exc.name or module_name.startswith(exc.name + ".")):
                continue
            raise
        errors += (getattr(module, class_name),)
    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--check", action="store_true",
        help="exit 1 on confirmed deviations; exit 2 if any lookup is incomplete",
    )
    ap.add_argument(
        "--require-complete", action="store_true",
        help="with --check, also exit 2 without credentials or manifest Drive targets",
    )
    args = ap.parse_args(argv)
    if args.require_complete and not args.check:
        ap.error("--require-complete requires --check")

    # Validated FIRST, and independently of Drive: a malformed exemption is a defect in
    # this file, not in anyone's sharing, so a machine without credentials must still
    # catch it rather than report a comfortable pass.
    deviations: list[str] = []
    for fid, reason in EXEMPT.items():
        if not str(reason).strip():
            deviations.append(f"{fid}: EXEMPT with no reason recorded — say why, or remove it")

    try:
        entries = manifest_ids()
        names = ", ".join(p.name for p in manifests()) or "(no download manifests found)"
    except (OSError, UnicodeError) as exc:
        if not args.require_complete:
            raise
        print(f"  UNKNOWN: manifest inputs unavailable ({type(exc).__name__}): {exc}")
        for line in deviations:
            print(f"  ✗ {line}")
        print("  audit incomplete: download manifests could not be read; no sharing was checked.")
        return 2
    print(f"{len(entries)} unique gdrive ids across {names}")
    if args.require_complete and not entries:
        for line in deviations:
            print(f"  ✗ {line}")
        print("  audit incomplete: no manifest Drive targets found; no sharing was checked.")
        return 2

    lookup_errors = _lookup_error_types() if SA_PATH.exists() else (OSError, HTTPException)
    try:
        service = drive_client()
    except lookup_errors as exc:
        print(f"  UNKNOWN: Drive client unavailable ({type(exc).__name__}): {exc}")
        for line in deviations:
            print(f"  ✗ {line}")
        print(
            f"Checked 0 of {len(entries)} file(s): 0 link-readable; "
            f"{len(deviations)} confirmed deviation(s); {len(entries)} unknown file(s)"
        )
        print("  audit incomplete: no file sharing was checked; retry the failed lookup.")
        return 2 if args.check else 0
    if service is None:
        print(f"  credentials absent ({SA_PATH.name}); sharing not checked.")
        for line in deviations:
            print(f"  ✗ {line}")
        if args.require_complete:
            print("  audit incomplete: credentials are required for this checkpoint.")
            return 2
        return 1 if (deviations and args.check) else 0

    open_count = 0
    checked_count = 0
    unknown: list[str] = []
    for manifest, fid in entries:
        try:
            info = describe(service, fid)
        except lookup_errors as exc:
            unknown.append(f"{fid} ({manifest}): lookup failed ({type(exc).__name__}): {exc}")
            continue
        checked_count += 1
        if info["link_readable"]:
            open_count += 1
        status = "link-readable" if info["link_readable"] else "RESTRICTED"
        print(f"  {status:14s} {info['name'][:52]:54s} {fid}")
        if info["discoverable"]:
            deviations.append(
                f"{info['name']} ({fid}): DISCOVERABLE — indexed and searchable, which "
                "the policy does not permit"
            )
        if not info["link_readable"] and fid not in EXEMPT:
            deviations.append(
                f"{info['name']} ({fid}): not link-readable, and not listed in EXEMPT. "
                "`just download` fails here for a non-member of the shared drive."
            )

    print(
        f"\nChecked {checked_count} of {len(entries)} file(s): {open_count} link-readable; "
        f"{len(deviations)} confirmed deviation(s); {len(unknown)} unknown file(s)"
    )
    for line in deviations:
        print(f"  ✗ {line}")
    for line in unknown:
        print(f"  UNKNOWN {line}")
    if deviations and args.check:
        print(
            "\nFor confirmed deviations only: review link access or the documented "
            "exemption against docs/GETTING_STARTED.md and issue #135."
        )
    if unknown:
        print("  audit incomplete: retry the failed lookups before judging those files' sharing.")
        return 2 if args.check else 0
    if deviations and args.check:
        return 1
    if not deviations:
        print("  ✓ every manifest file matches the recorded policy.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
