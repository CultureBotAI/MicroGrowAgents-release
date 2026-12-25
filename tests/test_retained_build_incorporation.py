"""Tests for passive source/build attribution under #1457."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/adhoc/inspect_retained_build_20261019.py"
spec = importlib.util.spec_from_file_location("retained_build", SCRIPT)
assert spec and spec.loader
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_external_headers_never_resolve_to_current_host(tmp_path):
    assert audit.resolve_retained("/usr/include/stdio.h", "/work/pkg-build", tmp_path) is None
    target = tmp_path / "sources/pkg/a.c"
    target.parent.mkdir(parents=True)
    target.write_text("source")
    assert audit.resolve_retained("../sources/pkg/a.c", "/work/pkg-build", tmp_path) == target


def test_path_escape_and_symlink_escape_are_not_followed(tmp_path):
    retained = tmp_path / "retained"
    retained.mkdir()
    (retained / "escape").symlink_to(tmp_path, target_is_directory=True)
    assert audit.resolve_retained("../../etc/passwd", "/work/build", retained) is None
    assert audit.resolve_retained("/work/escape/secret", "/work/build", retained) is None


def test_dependency_parser_preserves_per_object_membership():
    text = "a.o: #deps 2, deps mtime 1 (STALE)\n    ../a.c\n    /usr/include/a.h\n\nb.o: #deps 1, deps mtime 2 (VALID)\n    ../b.c\n\n"
    assert audit.parse_deps(text) == {"a.o": ["../a.c", "/usr/include/a.h"], "b.o": ["../b.c"]}


def test_missing_dependency_record_is_not_reported_as_empty_success():
    text = "generated.c: deps not found\na.o: #deps 1, deps mtime 1 (STALE)\n    a.c\n\n"
    assert audit.parse_deps(text) == {"a.o": ["a.c"]}


@pytest.mark.parametrize("text", [
    "a.o: #deps 2, deps mtime 1 (STALE)\n    ../a.c\n",
    "a.o: #deps 0, deps mtime 1 (STALE)\n\na.o: #deps 0, deps mtime 1 (STALE)\n",
    "unrecognized\n",
])
def test_dependency_parser_fails_closed(text):
    with pytest.raises(ValueError):
        audit.parse_deps(text)


def test_dependency_manifest_keeps_object_nodes_and_escapes_ninja_syntax():
    rendered = audit.dependency_manifest(["a.o", "dir/a b$c:o"])
    assert "build a.o: passive" in rendered
    assert "build dir/a$ b$$c$:o: passive" in rendered
    assert "deps = gcc" in rendered
    with pytest.raises(ValueError):
        audit.dependency_manifest(["a\nb.o"])


def test_source_identity_uses_exact_paths(tmp_path):
    import tarfile
    import io

    archive = tmp_path / "package.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for path, content in [("pkg/src/a.c", b"one"), ("pkg/other/a.c", b"two")]:
            member = tarfile.TarInfo(path)
            member.size = len(content)
            tar.addfile(member, io.BytesIO(content))
    index = audit.source_archive_index(archive)
    assert index["src/a.c"] == audit.digest(b"one")
    assert index["other/a.c"] == audit.digest(b"two")


def test_source_archive_duplicate_is_rejected(tmp_path):
    import tarfile

    archive = tmp_path / "dup.tar"
    with tarfile.open(archive, "w") as tar:
        tar.addfile(tarfile.TarInfo("pkg/a"))
        tar.addfile(tarfile.TarInfo("pkg/a"))
    with pytest.raises(ValueError, match="duplicate"):
        audit.source_archive_index(archive)


def test_input_record_distinguishes_source_member_identity_and_drift(tmp_path):
    source = tmp_path / "sources/pkg-1/src/unit.c"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"original")
    index = {"src/unit.c": audit.digest(b"original")}
    record = audit.describe_input("../sources/pkg-1/src/unit.c", "/work/build", tmp_path, "pkg-1", index)
    assert record["source_archive_member"] == "src/unit.c"
    assert record["source_archive_member_sha256"] == audit.digest(b"original")
    assert "source_archive_sha256" not in record
    assert record["source_comparison"] == "equal"
    source.write_bytes(b"changed")
    changed = audit.describe_input("../sources/pkg-1/src/unit.c", "/work/build", tmp_path, "pkg-1", index)
    assert changed["source_comparison"] == "differs"
    assert changed["sha256"] != changed["source_archive_member_sha256"]


def test_generated_c_output_is_not_a_native_object(tmp_path):
    generated = tmp_path / "build/generated.c"
    generated.parent.mkdir()
    generated.write_bytes(b"/* generated C */")
    native = tmp_path / "build/generated.c.o"
    native.write_bytes(b"\x7fELF" + b"\x00" * 20)
    assert audit.describe_output("generated.c", "/work/build", tmp_path)["kind"] == "generated-source"
    assert audit.describe_output("generated.c.o", "/work/build", tmp_path)["kind"] == "native-object"
    generated.rename(tmp_path / "build/missing")
    assert audit.describe_output("generated.c", "/work/build", tmp_path)["sha256"] is None


def test_libsvm_notice_locator_points_to_source_grant():
    summary_path = SCRIPT.with_name("summarize_numerical_incorporation_20261019.py")
    summary_spec = importlib.util.spec_from_file_location("summary", summary_path)
    assert summary_spec and summary_spec.loader
    summary = importlib.util.module_from_spec(summary_spec)
    summary_spec.loader.exec_module(summary)
    group = next(group for group in summary.GROUPS["scikit-learn"] if group[0] == "libsvm")
    assert group[3] == ["sklearn/svm/src/libsvm/svm.cpp"]
