"""Mutation controls for caller-owned file preservation assertions (#1277).

These tests exercise the existing refusal tests with real temporary objects. Only the
reported access time is controlled, because its update policy varies by filesystem.
"""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from tests import test_archived_reasoning_replay as archived
from tests import test_benchmark_output_preservation_1123 as benchmark
from tests.test_database import test_private_build_1023 as private_build

# Reuse the original real fixtures, without substituting their setup or refusal paths.
replay_case = archived.replay_case
builder = private_build.builder
publication_paths = private_build.publication_paths


def changing_access_time(monkeypatch: pytest.MonkeyPatch, observed: Path) -> list[int]:
    """Control only the observed object's atime while retaining actual metadata."""
    real_lstat = Path.lstat
    calls: list[int] = []

    def lstat(path: Path) -> os.stat_result:
        status = real_lstat(path)
        if path != observed:
            return status
        calls.append(len(calls) + 1)
        fields = {name: getattr(status, name) for name in dir(status) if name.startswith("st_")}
        fields["st_atime"] += calls[-1]
        fields["st_atime_ns"] += calls[-1] * 1_000_000_000
        return cast(os.stat_result, SimpleNamespace(**fields))

    monkeypatch.setattr(Path, "lstat", lstat)
    return calls


@pytest.mark.parametrize("kind", ["regular", "symlink", "directory"])
def test_private_build_preservation_allows_access_time_changes(
    publication_paths: tuple[Path, Path, Path], builder: Any,
    monkeypatch: pytest.MonkeyPatch, kind: str,
) -> None:
    calls = changing_access_time(monkeypatch, publication_paths[2])
    private_build.test_publication_reservation_preserves_preexisting_wal(publication_paths, builder, kind)
    assert len(calls) >= 2


@pytest.mark.parametrize("kind", ["populated", "empty", "file", "directory_link", "file_link", "dangling_link"])
def test_benchmark_preservation_allows_access_time_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str,
) -> None:
    calls = changing_access_time(monkeypatch, tmp_path / "output")
    benchmark.test_native_publication_preserves_every_existing_entry(tmp_path, kind)
    assert len(calls) >= 2


@pytest.mark.parametrize("field", [
    "st_mode", "st_ino", "st_dev", "st_nlink", "st_uid", "st_gid", "st_size",
    "st_mtime_ns", "st_ctime_ns",
])
def test_preservation_signature_retains_identity_and_change_fields(tmp_path: Path, field: str) -> None:
    """The atime exception must not hide any other previously protected field."""
    path = tmp_path / "retained"
    path.write_bytes(b"original")
    actual = path.lstat()
    changed = {name: getattr(actual, name) for name in dir(actual) if name.startswith("st_")}
    changed[field] += 1
    assert archived.unchanged_fields(cast(os.stat_result, SimpleNamespace(**changed))) != archived.unchanged_fields(actual)


def rewrite_same_bytes(path: Path) -> None:
    """Rewrite a real file while making the modification observable on coarse clocks."""
    before = path.lstat()
    path.write_bytes(path.read_bytes())
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns + 2_000_000_000))


@pytest.mark.parametrize(("kind", "mutation"), [
    ("directory", "rewrite"), ("file", "rewrite"), ("file", "replace"),
    ("directory", "extra"), ("directory", "contents"),
    ("leaf_link", "retarget"), ("dangling_link", "retarget"), ("parent_link", "retarget"),
    ("leaf_link", "remove"), ("dangling_link", "remove"), ("parent_link", "remove"),
])
def test_destination_assertions_detect_mutation_after_refusal(
    replay_case: dict[str, Any], monkeypatch: pytest.MonkeyPatch, kind: str, mutation: str,
) -> None:
    """Prove the actual refusal test catches caller-object damage, not just a hash change."""
    run_cli = archived.run_cli

    def refuse_then_damage(case: dict[str, Any], *extra: str) -> Any:
        result = run_cli(case, *extra)
        assert result.returncode != 0, result.stdout
        output = case["output_dir"]
        destination = output.parent if kind == "parent_link" else output
        retained = output / "retained.txt" if kind == "directory" else output
        if mutation == "rewrite":
            rewrite_same_bytes(retained)
        elif mutation == "replace":
            replacement = retained.with_name("replacement")
            replacement.write_bytes(retained.read_bytes())
            replacement.replace(retained)
        elif mutation == "contents":
            retained.write_bytes(b"modified")
        elif mutation == "extra":
            (destination / "unexpected").write_bytes(b"new file")
        else:
            destination.unlink()
            if mutation == "retarget":
                destination.symlink_to("different-target")
        return result

    monkeypatch.setattr(archived, "run_cli", refuse_then_damage)
    with pytest.raises((AssertionError, FileNotFoundError)):
        archived.test_existing_or_linked_destination_preserved(replay_case, kind)


def test_late_competitor_assertions_detect_identical_byte_rewrite(
    replay_case: dict[str, Any], monkeypatch: pytest.MonkeyPatch,
) -> None:
    from microgrowagents.analysis import archived_reasoning_replay as replay_module

    rename = replay_module._rename_exclusively

    def refuse_then_rewrite(parent: int, source: str, destination: str) -> None:
        try:
            rename(parent, source, destination)
        except FileExistsError:
            rewrite_same_bytes(replay_case["output_dir"] / "sentinel")
            raise

    monkeypatch.setattr(replay_module, "_rename_exclusively", refuse_then_rewrite)
    with pytest.raises(AssertionError):
        archived.test_atomic_publication_preserves_late_competitor(replay_case, monkeypatch, "nonempty")
