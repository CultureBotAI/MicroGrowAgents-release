"""The audit amendment preserves pinned records and excludes other failures (#864)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from run_codex_program import validated_runs  # noqa: E402

pytest_plugins = ["tests.test_codex_provenance_registration"]


@pytest.mark.parametrize(
    "change", [None, "missing", "duplicate", "hash", "commit", "cohort", "unlisted", "prefix"]
)
def test_prior_attempts_require_complete_exact_identity_pins(account, change):
    _, config, cfg, ledger, _, _, _ = account
    root = cfg.parent
    raw = json.loads(ledger.read_text())
    before = ledger.read_bytes()
    pin = {
        "run_id": raw["run_id"],
        "prereg_commit": raw["prereg_commit"],
        "cohort": raw["cohort"],
        "record_sha256": hashlib.sha256(
            json.dumps(raw, sort_keys=True, allow_nan=False).encode()
        ).hexdigest(),
    }
    amendment = {"prereg_id": "revised-cohort", "runs": [pin], "recertify_presend_recovery": []}
    amendment["register_prefix"] = {
        "path": str(ledger.relative_to(root)),
        "size_bytes": len(before),
        "sha256": hashlib.sha256(before).hexdigest(),
    }
    if change == "missing":
        amendment["runs"] = []
    elif change == "duplicate":
        amendment["runs"].append(pin)
    elif change in {"hash", "commit", "cohort"}:
        pin[{"hash": "record_sha256", "commit": "prereg_commit", "cohort": "cohort"}[change]] = (
            "wrong"
        )
    elif change == "unlisted":
        amendment["recertify_presend_recovery"] = ["not-pinned"]
    elif change == "prefix":
        amendment["register_prefix"]["sha256"] = "changed-prefix"
    (root / "carry.json").write_text(json.dumps(amendment))
    config["paths"]["carry_forward"] = "carry.json"
    config["prereg_id"] = "revised-cohort"
    if change:
        with pytest.raises(ValueError):
            validated_runs(root, config, [raw], "new-commit")
    else:
        rows = validated_runs(root, config, [raw], "new-commit")
        assert rows[0]["status"] == rows[0]["original_status"] == "VALID"
        assert rows[0]["prereg_commit"] == raw["prereg_commit"]
        assert rows[0]["trace_audit_revision"] == config["prereg_id"]
        with pytest.raises(ValueError, match="missing"):
            validated_runs(root, config, [], "new-commit")
    assert ledger.read_bytes() == before


def test_pinning_a_terminal_attempt_does_not_automatically_recertify_it(account):
    _, config, cfg, ledger, _, _, _ = account
    root = cfg.parent
    raw = json.loads(ledger.read_text())
    raw.update(status="INVALID_TRACE", trace_errors=["dispatch inference did not complete"])
    record = root / raw["work_path"] / "record.json"
    record.write_text(json.dumps(raw))
    pin = {
        "run_id": raw["run_id"],
        "prereg_commit": raw["prereg_commit"],
        "cohort": raw["cohort"],
        "record_sha256": hashlib.sha256(
            json.dumps(raw, sort_keys=True, allow_nan=False).encode()
        ).hexdigest(),
    }
    (root / "carry.json").write_text(json.dumps({"prereg_id": "revised", "runs": [pin]}))
    config["paths"]["carry_forward"] = "carry.json"
    config["prereg_id"] = "revised"
    rows = validated_runs(root, config, [raw], "new-commit")
    assert rows[0]["status"] == rows[0]["original_status"] == "INVALID_TRACE"
    assert json.loads(record.read_text()) == raw


@pytest.mark.parametrize("change", ["omitted_pin", "unlisted_file"])
def test_codex_audit_requires_the_complete_retained_artifact_inventory(account, change):
    """An omitted checksum must not be treated as an unchanged artifact (#865)."""
    _, config, cfg, ledger, _, _, _ = account
    raw = json.loads(ledger.read_text())
    work = cfg.parent / raw["work_path"]
    if change == "omitted_pin":
        del raw["artifacts"][str((work / "native.jsonl").relative_to(cfg.parent))]
    else:
        (work / "unlisted.json").write_text('{"retained":"outside inventory"}')
    (work / "record.json").write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="artifact inventory"):
        validated_runs(cfg.parent, config, [raw], raw["prereg_commit"])
