"""Investigation coverage is exact file/profile accounting, never audit clearance."""

import gzip
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


def helper():
    path = Path(__file__).resolve().parents[1] / "scripts/adhoc/index_incorporation_records_20261019.py"
    spec = importlib.util.spec_from_file_location("incorporation_index", path)
    assert spec is not None and spec.loader is not None
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def fixture(root, module):
    for name, (package, profiles) in module.EXPECTED.items():
        record = {"package": package, "binary_profiles": [{"profile": p} for p in profiles]}
        if name in module.DETAILS:
            filename = module.DETAILS[name]
            payload = json.dumps({"evidence": ["fixture"]}).encode()
            compressed = gzip.compress(payload, mtime=0)
            (root / filename).write_bytes(compressed)
            record["details"] = {"file": filename, "sha256": hashlib.sha256(compressed).hexdigest(), "uncompressed_sha256": hashlib.sha256(payload).hexdigest()}
        (root / name).write_text(json.dumps(record))


def test_index_declares_investigation_scope_without_claiming_completion(tmp_path):
    module = helper()
    fixture(tmp_path, module)
    result = module.build_index(tmp_path)
    assert result["package_count"] == 18
    assert result["investigated_profile_count"] == 36
    assert len(result["ledger_records"]) == 21
    assert len(result["detail_records"]) == 6
    assert result["exact_static_source_completeness_asserted"] is False
    assert result["legal_clearance_asserted"] is False


@pytest.mark.parametrize("mutation", ["missing", "extra", "wrong-package", "duplicate-profile", "changed-detail", "duplicate-json-key"])
def test_index_refuses_incomplete_or_ambiguous_records(tmp_path, mutation):
    module = helper()
    fixture(tmp_path, module)
    path = tmp_path / "wrapt.json"
    if mutation == "missing":
        path.unlink()
    elif mutation == "extra":
        (tmp_path / "wrapt-copy.json").write_bytes(path.read_bytes())
    elif mutation == "changed-detail":
        (tmp_path / "numpy-linux-build-details.json.gz").write_bytes(gzip.compress(b"{}"))
    elif mutation == "duplicate-json-key":
        path.write_text('{"package":"wrong","package":"wrapt"}')
    else:
        record = json.loads(path.read_text())
        if mutation == "wrong-package":
            record["package"] = "numpy"
        else:
            record["binary_profiles"].append(record["binary_profiles"][0])
        path.write_text(json.dumps(record))
    with pytest.raises(ValueError):
        module.build_index(tmp_path)
