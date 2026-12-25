#!/usr/bin/env python3
"""Refresh inventory Markdown without re-deriving absent campaign records.

Purpose: regenerate the corrected inventory scope wording for #1454/#1455/#1456.
Inputs: committed docs/architecture/agent_inventory.json and its current renderer.
Output: docs/architecture/agent_inventory.md only; the JSON stays byte-identical.
Date: 2026-10-19.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from build_agent_inventory import render_md  # noqa: E402


def main() -> None:
    """Render the retained inventory, preserving its source-dependent column values."""
    inventory_path = REPO_ROOT / "docs/architecture/agent_inventory.json"
    original = inventory_path.read_bytes()
    rendered = render_md(json.loads(original))
    inventory_path.with_suffix(".md").write_text(rendered, encoding="utf-8")
    if inventory_path.read_bytes() != original:
        raise RuntimeError("Inventory JSON changed during Markdown rendering")
    print(f"Rendered Markdown; unchanged inventory JSON sha256={hashlib.sha256(original).hexdigest()}")


if __name__ == "__main__":
    main()
