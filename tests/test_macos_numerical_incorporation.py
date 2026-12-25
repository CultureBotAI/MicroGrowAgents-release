"""Exact macOS wheel/source binding for the passive #1457 incorporation audit."""

import hashlib
import importlib.util
import zipfile
from pathlib import Path

import pytest


def module():
    path = Path(__file__).resolve().parents[1] / "scripts/adhoc/build_macos_numerical_incorporation_20261019.py"
    spec = importlib.util.spec_from_file_location("mac_numerical_audit", path)
    assert spec is not None and spec.loader is not None
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    return helper


def fixture_wheel(tmp_path, entries):
    target = tmp_path / "example.whl"
    with zipfile.ZipFile(target, "w") as wheel:
        for name, data in entries.items():
            wheel.writestr(name, data)
    return target, hashlib.sha256(target.read_bytes()).hexdigest()


def test_shipped_static_archive_is_distinct_from_tested_dynamic_inventory(tmp_path):
    helper = module()
    native = b"\xcf\xfa\xed\xfe" + bytes(28)
    wheel, checksum = fixture_wheel(tmp_path, {"pkg/module.so": native, "pkg/lib/numeric.a": b"!<arch>\n"})
    records, _, _ = helper.inspect_wheel(wheel, checksum, [{"path": "pkg/module.so", "sha256": helper.sha(native)}])
    assert [row["member"] for row in records if row["candidate_identity_verified"]] == ["pkg/module.so"]
    static, = [row for row in records if row["kind"] == "static archive"]
    assert static["member"] == "pkg/lib/numeric.a"
    assert not static["candidate_identity_verified"]


def test_unexpected_dynamic_member_cannot_be_silently_ignored(tmp_path):
    helper = module()
    native = b"\xcf\xfa\xed\xfe" + bytes(28)
    wheel, checksum = fixture_wheel(tmp_path, {"pkg/module.so": native, "pkg/extra.so": native})
    with pytest.raises(ValueError, match="Unrecorded dynamic"):
        helper.inspect_wheel(wheel, checksum, [{"path": "pkg/module.so", "sha256": helper.sha(native)}])


def test_empty_candidate_inventory_and_wrong_wheel_fail_closed(tmp_path):
    helper = module()
    wheel, checksum = fixture_wheel(tmp_path, {"LICENSE": b"notice"})
    with pytest.raises(ValueError, match="candidate inventory"):
        helper.inspect_wheel(wheel, checksum, [])
    with pytest.raises(ValueError, match="wheel checksum"):
        helper.inspect_wheel(wheel, "0" * 64, [{"path": "x.so", "sha256": "1" * 64}])


def test_log_reconfigure_and_generator_events_do_not_become_compiled_sources():
    helper = module()
    log = """+ meson setup --reconfigure /historic/source /historic/build
Cython compiler for the host machine: cython (cython 3.1.8)
[1/3] Generating scipy/special/generated.c with a custom command
[2/3] Compiling C object scipy/pkg.so.p/source.c.o
[3/3] Linking target scipy/pkg.so
"""
    parsed = helper.build_log_evidence(log)
    assert parsed["reconfigured_existing_build"]
    assert len(parsed["compilation_events"]) == 1
    assert len(parsed["generation_events"]) == 1
    assert len(parsed["link_events"]) == 1
    assert parsed["complete_compile_commands_recovered"] is False


def test_wheel_config_is_parsed_without_executing_it():
    helper = module()
    source = b'raise RuntimeError("do not execute")\nCONFIG = _cleanup({"Compilers": {"c": {"name": "clang", "version": "15.0.0", "commands": dangerous()}}, "Build Dependencies": {"blas": {"name": "accelerate", "found": bool("True")}}})'
    result = helper.config_literals(source)
    assert result["Compilers"]["c"] == {"name": "clang", "version": "15.0.0"}
    assert result["Build Dependencies"]["blas"] == {"name": "accelerate"}
