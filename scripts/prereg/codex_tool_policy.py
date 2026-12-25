"""Pin per-process Codex tool capabilities without changing the account cache."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

POLICY_ID = "codex-isolation-v2.1"
SURFACE_POLICY_ID = "codex-isolation-v2.2"
POLICY_IDS = {POLICY_ID, SURFACE_POLICY_ID}


def validate_catalog(
    path: Path, checksum: str, model: str, *, policy_id: str = POLICY_ID, arm: str | None = None
) -> None:
    """Reject catalog drift, extra models and unregistered tool capabilities."""
    if policy_id not in POLICY_IDS:
        raise ValueError("unregistered Codex tool policy")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != checksum:
        raise ValueError("model catalog checksum differs from registration")
    rows = json.loads(data)["models"]
    models = {"gpt-6-astra", "gpt-5.6-sol"}
    if len(rows) != 2 or {row["slug"] for row in rows} != models or model not in models:
        raise ValueError("model catalog contains unregistered models")
    controls: dict[str, Any] = {
        "apply_patch_tool_type": None,
        "shell_type": "disabled",
        "experimental_supported_tools": [],
    }
    if policy_id == SURFACE_POLICY_ID:
        if arm not in {"L0", "L1", "L2", "L3"}:
            raise ValueError("registered tool surface requires an arm")
        controls.update(
            tool_mode="code_mode_only" if arm in {"L2", "L3"} else None,
            multi_agent_version=None,
        )
    if any(key not in row or row[key] != value for row in rows for key, value in controls.items()):
        raise ValueError("model catalog exposes unregistered tool capabilities")


def registered_policy(
    root: Path, path: str, model: str, arm: str | None = None, *, expected_id: str | None = None
) -> dict[str, Any]:
    """Load the frozen policy and verify its local account-catalog artifact."""
    policy = json.loads((root / path).read_text())
    if expected_id is not None and policy["id"] != expected_id:
        raise ValueError("tool policy identity differs from the configuration")
    if policy["id"] not in POLICY_IDS:
        raise ValueError("unregistered Codex tool policy")
    selected = policy
    if policy["id"] == SURFACE_POLICY_ID:
        selected = policy["catalogs"]["tools" if arm in {"L2", "L3"} else "no_tools"]
    catalog = root / selected["catalog_path"]
    if not catalog.resolve().is_relative_to(root.resolve()):
        raise ValueError("model catalog is outside the registered repository")
    validate_catalog(catalog, selected["catalog_sha256"], model, policy_id=policy["id"], arm=arm)
    return {
        "id": policy["id"],
        "catalog_path": str(catalog),
        "catalog_sha256": selected["catalog_sha256"],
    }
