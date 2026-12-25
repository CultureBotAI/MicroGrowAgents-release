"""Fail-closed checks for #1457's retained Pillow CI metadata supplement."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest


def helper() -> Any:
    path = Path(__file__).parents[1] / "scripts/adhoc/summarize_pillow_build_metadata_20261019.py"
    spec = importlib.util.spec_from_file_location("pillow_build_metadata", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_receipt_refuses_changed_bytes(tmp_path: Path) -> None:
    module = helper()
    payload = tmp_path / "jobs.json"
    payload.write_bytes(b"{}")
    receipt = {"path": "jobs.json", "sha256": hashlib.sha256(b"{}").hexdigest(),
               "url": module.JOBS_URL, "final_url": module.JOBS_URL, "status": 200}
    (tmp_path / "receipt.json").write_text(json.dumps(receipt))
    assert module.read_bound(tmp_path, module.JOBS_URL)[0] == b"{}"
    payload.write_bytes(b"{ }")
    with pytest.raises(ValueError, match="SHA256"):
        module.read_bound(tmp_path, module.JOBS_URL)


def test_refuses_partial_job_page_and_other_run() -> None:
    module = helper()
    with pytest.raises(ValueError, match="incomplete"):
        module.summarize_jobs({"total_count": 1, "jobs": []})
    job = {"id": 1, "run_id": 1, "head_sha": module.PILLOW_REV, "run_attempt": 2}
    with pytest.raises(ValueError, match="run identity"):
        module.summarize_jobs({"total_count": 1, "jobs": [job]})


def test_distinguishes_surviving_previous_attempt_job() -> None:
    module = helper()
    jobs = [{"id": attempt, "run_id": module.RUN_ID, "head_sha": module.PILLOW_REV,
             "run_attempt": attempt, "name": "manylinux_2_28 aarch64", "status": "completed",
             "conclusion": "success", "started_at": "2026-07-01T09:00:00Z",
             "completed_at": "2026-07-01T10:00:00Z"} for attempt in (1, 2)]
    result = module.summarize_jobs({"total_count": 2, "jobs": jobs})
    assert [job["run_attempt"] for job in result] == [1, 2]


def test_refuses_path_escape(tmp_path: Path) -> None:
    module = helper()
    receipt = {"path": "../jobs.json", "sha256": "0" * 64, "url": module.JOBS_URL,
               "final_url": module.JOBS_URL, "status": 200}
    (tmp_path / "receipt.json").write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="basename"):
        module.read_bound(tmp_path, module.JOBS_URL)


def test_image_default_is_bound_to_resolved_source_commit() -> None:
    module = helper()
    tag: dict[str, Any] = {"ref": "refs/tags/v4.0.0", "object": {"type": "commit", "sha": "0" * 40}}
    with pytest.raises(ValueError, match="cibuildwheel source"):
        module.summarize_images(tag, b"[aarch64]\nmanylinux_2_28 = example:tag\n")
    tag["object"]["sha"] = module.CIBW_REV
    assert module.summarize_images(tag, b"[aarch64]\nmanylinux_2_28 = example:tag\n")["default_image_tag"] == "example:tag"
