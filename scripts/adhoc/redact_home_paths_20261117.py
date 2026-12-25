#!/usr/bin/env python3
"""Replace hard-coded home-directory paths in tracked, unpinned files (#1602).

Purpose: owner decision of 2026-11-17 on #1602. Home-directory paths are redacted in this
repository before the release commit. Behaviour is kept: a script's repository root
becomes ``Path(__file__).resolve().parents[1]``; a file under the home directory becomes
``Path.home() / ...``; prose and configuration use ``~/``. The pattern is generic
(``/Users/<name>/``), so no user name is written here.

Files that other records hash, or that the freeze pins (licence-audit records, hash
manifests, gap records), are NOT edited; they are listed for the owner in the pull request.

Input:  the tracked files named in EDITS (read and rewritten in place).
Output: the rewritten files. Each rule must match exactly the expected number of times,
        or nothing is written.
Serves: #1602. Date: 2026-11-17.
"""

from __future__ import annotations

from pathlib import Path
import re
import sys

REPO = Path(__file__).resolve().parents[2]
HOME = r"/Users/[A-Za-z0-9._-]+/"
CHECKOUT = HOME + r"Documents/VIMSS/ontology/KG-Hub/KG-Microbe/MicroGrowAgents/MicroGrowAgents"

ROOT_OF_SCRIPT = 'Path(__file__).resolve().parents[1]'
BASE_DIR_SCRIPTS = [
    "scripts/create_v7_from_v6.py",
    "scripts/create_v7_random_from_v7.py",
    "scripts/generate_concentration_summary.py",
    "scripts/generate_lhs_plate_design.py",
    "scripts/generate_lhs_plate_design_v3_phosphate_stock.py",
    "scripts/generate_lhs_plate_design_v4_no_citrate.py",
    "scripts/generate_lhs_plate_design_v5_conservative.py",
    "scripts/generate_lhs_plate_design_v6_replicated.py",
    "scripts/generate_lhs_scatterplot_matrix.py",
    "scripts/replicate_v5_to_v6.py",
    "scripts/select_subset_v5_to_v6.py",
    "scripts/select_subset_v5_to_v7.py",
]
HOME_FILE_SCRIPTS = [
    "scripts/audit_manifest_sharing.py",
    "scripts/check_drive_locations.py",
    "scripts/gdoc/check_comments.py",
    "scripts/gdoc/publish_gdoc.py",
    "scripts/gdoc/snapshot_gdoc.py",
    "scripts/upload_to_gdrive.py",
]
PROSE = [
    ".agents/skills/edit-gdoc/SKILL.md",
    ".claude/project.yaml",
    ".claude/prompts/V8_QUICK_START.md",
    ".claude/provenance/manifest-template.yaml",
    "docs/AUDIT_REPORT_BBOP_SKILLS.md",
    "docs/RECONCILE_AGENT_QUICKSTART.md",
]

# (path, pattern, replacement, expected count)
EDITS: list[tuple[str, str, str, int]] = []
for name in BASE_DIR_SCRIPTS:
    EDITS.append((name, r'Path\("' + CHECKOUT + r'"\)', ROOT_OF_SCRIPT, 1))
EDITS.append((
    "scripts/generate_architecture_diagrams_v2.py",
    r'Path\("' + CHECKOUT + r'/docs/architecture"\)',
    ROOT_OF_SCRIPT + ' / "docs" / "architecture"', 1,
))
for name in HOME_FILE_SCRIPTS:
    EDITS.append((name, r'Path\(\n(\s+)"' + HOME, r'Path.home() / (\n\1"', 1))
EDITS.append((
    "scripts/package_v7_only.sh",
    r'BASE_DIR="' + CHECKOUT + '"',
    'BASE_DIR="$(cd "$(dirname "$0")/.." && pwd)"', 1,
))
EDITS.append((
    "scripts/pdf_downloads/convert_pdfs_to_markdown.py",
    r"Based on: " + HOME + r"Documents/VIMSS/ontology/bridge2ai/data-sheets-schema/aurelian/",
    "Based on: aurelian's ", 1,
))
for name in PROSE:
    EDITS.append((name, HOME, "~/", -1))


def apply(edits: list[tuple[str, str, str, int]]) -> dict[str, str]:
    """Return the new text of every file; refuse if any rule matches an unexpected count."""
    texts: dict[str, str] = {}
    for name, pattern, replacement, expected in edits:
        text = texts.get(name) or (REPO / name).read_text(encoding="utf-8")
        new, count = re.subn(pattern, replacement, text)
        if (expected >= 0 and count != expected) or (expected < 0 and count == 0):
            raise ValueError(f"{name}: pattern matched {count} time(s), expected {expected}")
        texts[name] = new
    for name, text in texts.items():
        if re.search(HOME, text):
            raise ValueError(f"{name}: a home-directory path remains")
    return texts


def main() -> int:
    """Rewrite the files only after every rule has matched as expected."""
    texts = apply(EDITS)
    for name, text in texts.items():
        (REPO / name).write_text(text, encoding="utf-8")
    print(f"rewrote {len(texts)} file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
