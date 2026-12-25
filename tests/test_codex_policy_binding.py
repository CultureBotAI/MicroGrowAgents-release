"""The production configuration must select its declared Codex policy (#861)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from run_codex_program import CONFIG, require_config_member  # noqa: E402
from codex_tool_policy import SURFACE_POLICY_ID, registered_policy  # noqa: E402


def test_default_configuration_selects_the_current_audit_registration():
    """#907: the default and explicit continuation must select the same frozen account."""
    config = yaml.safe_load(CONFIG.read_text())
    assert config["prereg_id"] == "agentic-prereg-codex-v2.2.8"
    assert config["execution"]["requires_tag"] == config["prereg_id"]
    require_config_member(ROOT, ROOT / config["paths"]["protocol_inventory"], CONFIG)


def test_default_configuration_selects_the_current_surface_policy():
    config = yaml.safe_load(CONFIG.read_text())
    policy = json.loads((ROOT / config["paths"]["tool_policy"]).read_text())
    assert policy["id"] == SURFACE_POLICY_ID
    assert config["execution"]["tool_policy_id"] == SURFACE_POLICY_ID
    assert set(policy["catalogs"]) == {"no_tools", "tools"}


@pytest.mark.parametrize("expected", ["codex-isolation-v2.1", SURFACE_POLICY_ID])
def test_selected_policy_must_match_declared_identity(tmp_path, expected):
    catalog = tmp_path / "catalog.json"
    catalog.write_text(
        json.dumps(
            {
                "models": [
                    {
                        "slug": model,
                        "apply_patch_tool_type": None,
                        "shell_type": "disabled",
                        "experimental_supported_tools": [],
                        "multi_agent_version": None,
                        "tool_mode": None,
                    }
                    for model in ("gpt-6-astra", "gpt-5.6-sol")
                ]
            }
        )
    )
    policy = {
        "id": SURFACE_POLICY_ID,
        "catalogs": {
            "no_tools": {
                "catalog_path": catalog.name,
                "catalog_sha256": hashlib.sha256(catalog.read_bytes()).hexdigest(),
            }
        },
    }
    (tmp_path / "policy.json").write_text(json.dumps(policy))
    if expected != SURFACE_POLICY_ID:
        with pytest.raises(ValueError, match="policy identity"):
            registered_policy(tmp_path, "policy.json", "gpt-6-astra", "L1", expected_id=expected)
    else:
        result = registered_policy(
            tmp_path, "policy.json", "gpt-6-astra", "L1", expected_id=expected
        )
        assert result["id"] == SURFACE_POLICY_ID
