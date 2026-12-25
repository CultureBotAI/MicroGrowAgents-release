"""Guard exact-byte retention of #1457 Linux lineage evidence."""
from __future__ import annotations

import gzip
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


SPEC = importlib.util.spec_from_file_location("retain_linux_lineage", Path(__file__).parents[1] / "scripts/adhoc/retain_linux_link_lineage_20261019.py")
assert SPEC is not None and SPEC.loader is not None
retain = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(retain)


def fixture(tmp_path: Path, package: str = "numpy") -> tuple[Path, Path, bytes]:
    helpers = tmp_path / "helpers"
    helpers.mkdir(exist_ok=True)
    helper = helpers / "join_linux_link_lineage_20261019.py"
    helper.write_bytes(b"retained helper fixture\n")
    report = {"package": package, "profile": "linux-aarch64-cp313", "schema": "mga-linux-link-lineage-v1",
              "helper_sha256": hashlib.sha256(helper.read_bytes()).hexdigest(), "helper_dependencies": {},
              "summary": {"package": package}, "observed_files_unchanged_after_read": 2}
    raw = (json.dumps(report, indent=3) + "\n").encode()
    source = tmp_path / f"source-{package}"
    source.mkdir()
    (source / f"{package}-link-lineage.json").write_bytes(raw)
    (source / "receipt.json").write_text(json.dumps({"result": f"{package}-link-lineage.json", "sha256": hashlib.sha256(raw).hexdigest(),
        "helper_sha256": report["helper_sha256"], "summary": report["summary"], "observed_files_unchanged_after_read": 2}))
    return source, helpers, raw


def test_retention_preserves_exact_serialized_bytes_and_refuses_overwrite(tmp_path: Path) -> None:
    source, helpers, raw = fixture(tmp_path)
    root = tmp_path / "retained"
    retain.retain_package(source, root, "numpy", helpers)
    packed = (root / "numpy/numpy-link-lineage.json.gz").read_bytes()
    assert gzip.decompress(packed) == raw
    assert (root / "numpy/receipt.json").read_bytes() == (source / "receipt.json").read_bytes()
    assert packed == retain.deterministic_gzip(raw)
    with pytest.raises(FileExistsError):
        retain.retain_package(source, root, "numpy", helpers)


def test_changed_raw_result_refuses_without_creating_destination(tmp_path: Path) -> None:
    source, helpers, _ = fixture(tmp_path)
    path = source / "numpy-link-lineage.json"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="result hash"):
        retain.retain_package(source, tmp_path / "retained", "numpy", helpers)
    assert not (tmp_path / "retained").exists()


def test_finalize_requires_all_packages_and_revalidates_compressed_contents(tmp_path: Path) -> None:
    root = tmp_path / "retained"
    source, helpers, _ = fixture(tmp_path)
    retain.retain_package(source, root, "numpy", helpers)
    with pytest.raises(ValueError, match="package set"):
        retain.finalize(root, helpers)
    for package in ("scipy", "scikit-learn"):
        source, helpers, _ = fixture(tmp_path, package)
        retain.retain_package(source, root, package, helpers)
    path = root / "scipy/scipy-link-lineage.json.gz"
    original = path.read_bytes()
    path.write_bytes(retain.deterministic_gzip(gzip.decompress(original) + b" "))
    with pytest.raises(ValueError, match="result hash"):
        retain.finalize(root, helpers)
    assert not (root / "index.json").exists()
    path.write_bytes(original)
    result = retain.finalize(root, helpers)
    assert set(result["packages"]) == {"numpy", "scipy", "scikit-learn"}
