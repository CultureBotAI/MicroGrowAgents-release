#!/usr/bin/env python3
"""Summarize Pillow CI metadata for #1457 (2026-10-19), without running Pillow.

Inputs: five receipt-bound fetch directories from recover_pillow_incorporation.
Output: a new technical JSON summary; mutable CI state is distinguished from
the immutable requirements blob. This does not recover consumed build inputs.
"""
from __future__ import annotations

import argparse
import configparser
import hashlib
import json
from pathlib import Path
from typing import Any

RUN_ID = 28508597348
PILLOW_REV = "bb1d8e8ab8d29048624d96e3ee53cecf7c13d13d"
JOBS_URL = f"https://api.github.com/repos/python-pillow/Pillow/actions/runs/{RUN_ID}/attempts/2/jobs?per_page=100"
ARTIFACTS_URL = f"https://api.github.com/repos/python-pillow/Pillow/actions/runs/{RUN_ID}/artifacts?per_page=100"
REQUIREMENTS_URL = f"https://raw.githubusercontent.com/python-pillow/Pillow/{PILLOW_REV}/.ci/requirements-cibw.txt"
REQUIREMENTS_BLOB = "3ab830c0ee43f0598c9e5907a4dfa64a09dbc0ed"
CIBW_REV = "f03ac7617d6cff873ccf24cc0d567ef5ba5a9e6d"
CIBW_TAG_URL = "https://api.github.com/repos/pypa/cibuildwheel/git/ref/tags/v4.0.0"
CIBW_IMAGES_URL = f"https://raw.githubusercontent.com/pypa/cibuildwheel/{CIBW_REV}/cibuildwheel/resources/pinned_docker_images.cfg"


def read_bound(directory: Path, expected_url: str) -> tuple[bytes, dict[str, Any]]:
    """Require the expected retrieval URL, contained basename and exact bytes."""
    receipt: dict[str, Any] = json.loads((directory / "receipt.json").read_bytes())
    name = receipt["path"]
    if not isinstance(name, str) or not name or Path(name).name != name or name in {".", ".."}:
        raise ValueError("receipt path must be a basename")
    path = directory / name
    if path.is_symlink() or not path.resolve().is_relative_to(directory.resolve()):
        raise ValueError("receipt path escapes directory")
    if receipt.get("url") != expected_url or receipt.get("final_url") != expected_url or receipt.get("status") != 200:
        raise ValueError("unexpected retrieval URL or status")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != receipt.get("sha256"):
        raise ValueError("receipt SHA256 mismatch")
    return data, receipt


def summarize_jobs(document: dict[str, Any]) -> list[dict[str, Any]]:
    """Retain job outcomes without treating overall workflow failure as build failure."""
    jobs = document["jobs"]
    if document.get("total_count") != len(jobs):
        raise ValueError("incomplete job page")
    if len({job["id"] for job in jobs}) != len(jobs):
        raise ValueError("duplicate job identity")
    fields = ("id", "name", "run_attempt", "status", "conclusion", "started_at", "completed_at")
    result = []
    for job in jobs:
        if job.get("run_id") != RUN_ID or job.get("head_sha") != PILLOW_REV or job.get("run_attempt") not in {1, 2}:
            raise ValueError("unexpected job run identity")
        result.append({key: job[key] for key in fields})
    return result


def summarize_images(tag: dict[str, Any], config: bytes) -> dict[str, str]:
    """Bind the retrieved release ref to a source recipe, not an executed image."""
    if tag.get("ref") != "refs/tags/v4.0.0" or tag.get("object", {}).get("type") != "commit" or tag["object"].get("sha") != CIBW_REV:
        raise ValueError("unexpected cibuildwheel source identity")
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(config.decode("utf-8"))
    return {"source_commit": CIBW_REV, "default_image_tag": parser["aarch64"]["manylinux_2_28"],
            "status": "default recipe only; historical consumption and image digest unverified"}


def summarize(root: Path) -> dict[str, Any]:
    """Bind the saved sources and state the limits of the recovered metadata."""
    jobs_data, jobs_receipt = read_bound(root / "jobs", JOBS_URL)
    artifacts_data, artifacts_receipt = read_bound(root / "artifacts", ARTIFACTS_URL)
    requirements, requirements_receipt = read_bound(root / "cibw", REQUIREMENTS_URL)
    tag_data, tag_receipt = read_bound(root / "cibw-tag", CIBW_TAG_URL)
    images_data, images_receipt = read_bound(root / "cibw-images", CIBW_IMAGES_URL)
    actual_blob = hashlib.sha1(f"blob {len(requirements)}\0".encode() + requirements).hexdigest()
    if actual_blob != REQUIREMENTS_BLOB:
        raise ValueError("requirements Git blob mismatch")
    artifacts = json.loads(artifacts_data)
    if artifacts.get("total_count") != len(artifacts["artifacts"]):
        raise ValueError("incomplete artifact page")
    return {
        "issue": 1457,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "run_id": RUN_ID, "head_sha": PILLOW_REV,
        "jobs": summarize_jobs(json.loads(jobs_data)),
        "current_artifacts": [{key: item[key] for key in ("id", "name", "expired", "size_in_bytes")}
                              for item in artifacts["artifacts"]],
        "requirements_text": requirements.decode("utf-8"),
        "requirements_git_blob_sha1": actual_blob,
        "cibuildwheel_image_default": summarize_images(json.loads(tag_data), images_data),
        "source_receipts": {"jobs": jobs_receipt, "artifacts": artifacts_receipt,
                            "requirements": requirements_receipt, "cibuildwheel_tag": tag_receipt,
                            "cibuildwheel_images": images_receipt},
        "limits": [
            "CI job and artifact lists are retrieved mutable metadata, not a historical cache snapshot.",
            "The attempt-2 job list can include successful jobs retained from attempt 1; each attempt is recorded.",
            "An empty current artifact list does not prove that artifacts were never uploaded.",
            "Pinned cibuildwheel requirement does not establish the executed tool bytes or build-image digest.",
            "The retrieved release tag maps to the recorded source commit; image defaults do not prove historical overrides or consumption.",
            "No dependency cache, fallback archive hashes or original build logs are recovered by these lookups.",
            "No candidate software is installed or executed; publisher signatures are covered separately.",
        ],
    }


def main() -> None:
    """Write one new summary, refusing to replace an existing record."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = summarize(args.input)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    main()
