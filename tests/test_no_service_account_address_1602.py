"""#1602 (owner decision 2026-11-20, "Targeted"): no Google service-account address is tracked.

The scripts that talk to Google read the account from the credentials file they were given
(``Credentials.service_account_email``), and the docs and download configurations describe
it rather than naming it. A copied address would ship in the public clean tree.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SERVICE_ACCOUNT = re.compile(r"[A-Za-z0-9._-]+@[A-Za-z0-9-]+\.iam\.gserviceaccount\.com")


def _tracked() -> list[str]:
    done = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "-z"], capture_output=True, check=False
    )
    if done.returncode != 0 or not done.stdout:
        pytest.skip("not a Git checkout")
    return [path for path in done.stdout.decode().split("\0") if path]


def test_no_tracked_file_names_a_service_account() -> None:
    hits = []
    for path in _tracked():
        target = REPO / path
        if target.is_symlink() or not target.is_file():
            continue
        try:
            text = target.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if SERVICE_ACCOUNT.search(text):
            hits.append(path)
    assert hits == []


@pytest.mark.parametrize(
    "script", ["scripts/gdoc/publish_gdoc.py", "scripts/gdoc/snapshot_gdoc.py"]
)
def test_gdoc_scripts_name_the_account_from_their_credentials(script: str) -> None:
    text = (REPO / script).read_text(encoding="utf-8")
    assert "SA_EMAIL" not in text
    assert "creds.service_account_email" in text
