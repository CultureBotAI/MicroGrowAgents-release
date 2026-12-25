#!/usr/bin/env python3
"""Take the literature-API contact address from the environment, not from source (#1602).

Purpose: owner decision of 2026-11-17 on #1602. Contact addresses in documentation stay;
a personal address hard-coded as the default contact for literature APIs (Unpaywall,
CrossRef and similar) is removed. Each default becomes ``os.environ.get("MGA_CONTACT_EMAIL",
"")``, so the address is supplied per machine and never committed. A docstring example
becomes a placeholder. The address is matched by its domain, so it is not written here.

Input:  the tracked files in RULES (rewritten in place).
Output: the rewritten files; ``import os`` is added where missing. Each rule must match
        exactly its expected count, or nothing is written.
Serves: #1602. Date: 2026-11-17.
"""

from __future__ import annotations

from pathlib import Path
import re
import sys

REPO = Path(__file__).resolve().parents[2]
ADDRESS = r'"[A-Za-z0-9._%+-]+@lbl\.gov"'
FROM_ENV = 'os.environ.get("MGA_CONTACT_EMAIL", "")'

SCRIPTS = {
    "scripts/doi_validation/validate_failed_dois.py": 2,
    "scripts/doi_validation/find_correct_dois.py": 1,
    "scripts/pdf_downloads/download_all_pdfs_automated.py": 1,
    "scripts/pdf_downloads/retry_failed_dois_with_fallbackpdf.py": 1,
    "scripts/pdf_downloads/download_corrected_dois_pdfs.py": 1,
    "scripts/pdf_downloads/test_fallbackpdf_integration.py": 2,
    "scripts/pdf_downloads/download_all_csv_pdfs.py": 1,
    "scripts/enrichment/run_enrichment_cleaned.py": 1,
}
DOCSTRING = ("src/microgrowagents/agents/csv_all_dois_enrichment_agent.py", 1)


def _add_import_os(text: str) -> str:
    """Insert ``import os`` before the first module-level import other than __future__."""
    if re.search(r"^import os$", text, flags=re.MULTILINE):
        return text
    lines = text.split("\n")
    for index, line in enumerate(lines):
        if (line.startswith("import ") or line.startswith("from ")) and "__future__" not in line:
            lines.insert(index, "import os")
            return "\n".join(lines)
    raise ValueError("no module-level import to anchor 'import os'")


def rewrite() -> dict[str, str]:
    """Return the new text of every file; refuse on an unexpected match count."""
    texts: dict[str, str] = {}
    for name, expected in SCRIPTS.items():
        text = (REPO / name).read_text(encoding="utf-8")
        new, count = re.subn(ADDRESS, FROM_ENV, text)
        if count != expected:
            raise ValueError(f"{name}: matched {count} time(s), expected {expected}")
        texts[name] = _add_import_os(new)
    name, expected = DOCSTRING
    text = (REPO / name).read_text(encoding="utf-8")
    new, count = re.subn(ADDRESS, '"you@example.org"', text)
    if count != expected:
        raise ValueError(f"{name}: matched {count} time(s), expected {expected}")
    texts[name] = new
    for name, text in texts.items():
        if re.search(ADDRESS[1:-1], text):
            raise ValueError(f"{name}: an address remains")
    return texts


def main() -> int:
    """Rewrite the files only after every rule has matched as expected."""
    texts = rewrite()
    for name, text in texts.items():
        (REPO / name).write_text(text, encoding="utf-8")
    print(f"rewrote {len(texts)} file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
