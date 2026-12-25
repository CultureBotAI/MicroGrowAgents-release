"""Test source-role classification used by the passive #1457 Rust audit."""

import importlib.util
import copy
import subprocess
import zipfile
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[1] / "scripts/adhoc/build_rust_incorporation_ledger_20261019.py"
SPEC = importlib.util.spec_from_file_location("rust_ledger", PATH)
assert SPEC and SPEC.loader
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def graph():
    packages = []
    nodes = []
    edges = {"root": [("runtime", None), ("builder", "build"), ("testonly", "dev"), ("macro", None)],
             "runtime": [], "builder": [("hostlib", None)], "testonly": [],
             "macro": [("syntax", None)], "hostlib": [], "syntax": []}
    for name, deps in edges.items():
        packages.append({"id": name, "name": name, "version": "1.0.0",
                         "targets": [{"kind": ["proc-macro" if name == "macro" else "lib"]}]})
        nodes.append({"id": name, "deps": [{"pkg": dep, "dep_kinds": [{"kind": kind}]} for dep, kind in deps]})
    return {"packages": packages, "resolve": {"root": "root", "nodes": nodes}}


def test_host_tools_and_proc_macro_dependencies_are_not_target_libraries():
    roles = audit.classify_graph(graph(), {item["name"] for item in graph()["packages"]})
    assert roles["runtime"] == {"target-library"}
    assert roles["builder"] == {"host-build-dependency"}
    assert roles["hostlib"] == {"host-build-dependency"}
    assert roles["macro"] == {"host-proc-macro"}
    assert roles["syntax"] == {"host-macro-dependency"}
    assert "testonly" not in roles


def test_unselected_dependency_is_not_counted_as_incorporated():
    roles = audit.classify_graph(graph(), {"root", "runtime"})
    assert set(roles) == {"root", "runtime"}


@pytest.mark.parametrize("selected", [set(), {"runtime"}])
def test_missing_root_or_empty_selection_refuses_success(selected):
    with pytest.raises(ValueError):
        audit.classify_graph(graph(), selected)


def test_tree_parser_keeps_feature_values_and_rejects_empty_output():
    parsed = audit.parse_tree("0root v1.0.0 | features=\n1runtime v1.0.0 | features=std,fast (*)\n")
    assert parsed["runtime"]["features"] == ["fast", "std"]
    with pytest.raises(ValueError):
        audit.parse_tree("")


def wheel_receipt(tmp_path):
    text = "/rustc/" + "a" * 40 + "/library/core/src/lib.rs"
    data = b"\x7fELF\x00" + text.encode() + b"\x00"
    path = tmp_path / "example.whl"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("pkg/module.so", data)
    return {"path": str(path), "sha256": audit.digest(path.read_bytes()), "metadata": [],
            "native_members": [{"member": "pkg/module.so", "sha256": audit.digest(data),
                                "rust_source_references": [{"offset": 5, "text": text}],
                                "compiler_source_commits": ["a" * 40]}]}


def test_binary_observation_receipt_is_revalidated_against_archive(tmp_path):
    receipt = wheel_receipt(tmp_path)
    audit.validate_wheel_observations([receipt])


@pytest.mark.parametrize("change", ["offset", "text", "hash", "compiler", "missing_native", "missing_reference"])
def test_tampered_native_observations_fail_closed(tmp_path, change):
    receipt = copy.deepcopy(wheel_receipt(tmp_path))
    native = receipt["native_members"][0]
    if change == "offset":
        native["rust_source_references"][0]["offset"] += 1
    elif change == "text":
        native["rust_source_references"][0]["text"] += "fake"
    elif change == "hash":
        native["sha256"] = "0" * 64
    elif change == "compiler":
        native["compiler_source_commits"] = ["b" * 40]
    elif change == "missing_native":
        receipt["native_members"] = []
    else:
        native["rust_source_references"] = []
    with pytest.raises(ValueError):
        audit.validate_wheel_observations([receipt])


def test_empty_wheel_observations_are_not_valid():
    with pytest.raises(ValueError):
        audit.validate_wheel_observations([])


def test_github_object_endpoint_rejects_array_response(tmp_path, monkeypatch):
    script = PATH.with_name("inspect_rust_incorporation_20261019.py")
    spec = importlib.util.spec_from_file_location("rust_inspect", script)
    assert spec and spec.loader
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    monkeypatch.setattr(helper.subprocess, "run", lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 0, stdout=b"[]", stderr=b""))
    with pytest.raises(ValueError, match="object"):
        helper.gh("repos/example/project/commits/tag", tmp_path / "response.json")
