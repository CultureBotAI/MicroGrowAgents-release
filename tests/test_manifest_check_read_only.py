"""Regression: provenance CLI checks preserve cold and warm caches (#1106)."""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from microgrowagents.provenance.builder import orchestrator, runtime

_NAMES = (
    "round0_manifest.yaml",
    "round1_manifest.yaml",
    "round2_manifest.yaml",
    "campaign_index.yaml",
)
_DATA = b"small real provenance input\n"


def _snapshot(root: Path) -> dict[str, tuple[object, ...]]:
    """Include ignored files, directories, bytes and mutation-sensitive metadata."""
    result: dict[str, tuple[object, ...]] = {}
    for path in [root, *sorted(root.rglob("*"))]:
        stat = path.lstat()
        result[str(path.relative_to(root))] = (
            stat.st_mode, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino,
            path.read_bytes() if path.is_file() else None,
        )
    return result


@pytest.fixture
def tiny_builder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> tuple[Path, Path, Callable[[], tuple[tuple[str, dict], ...]]]:
    """Isolate campaign assembly; retain the real CLI, hashing, cache and YAML I/O."""
    source = tmp_path / "input.bin"
    source.write_bytes(_DATA)
    output = tmp_path / "data" / "provenance"
    cache = output / ".describe_file_cache.json"
    monkeypatch.setattr(runtime, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(runtime, "_HASH_CACHE_PATH", cache)
    monkeypatch.setattr(runtime, "_HASH_CACHE_MIN_BYTES", 1)
    monkeypatch.setattr(runtime, "_hash_cache", None)
    monkeypatch.setattr(orchestrator, "_MISSING_ARTIFACTS", [])

    def assemble() -> tuple[tuple[str, dict], ...]:
        digest = runtime.describe_file("input.bin")["sha256"]
        return _manifests(digest)

    monkeypatch.setattr(orchestrator, "build_all", assemble)
    monkeypatch.setattr(sys, "argv", ["build_provenance_manifest.py", "--check",
                                     "--output-dir", str(output)])
    return output, cache, assemble


def _manifests(digest: str) -> tuple[tuple[str, dict], ...]:
    summary = {"total_activities": 0, "deterministic_closure": [],
               "closure_coverage_fraction": 0, "entities_pinned": 1,
               "entities_pinnable": 1, "boundary_activities": []}
    return tuple((name, {"input_sha256": digest, "reproducibility": summary, "gaps": []})
                 for name in _NAMES)


@pytest.mark.parametrize("manifest_state", ["absent", "fresh", "stale"])
@pytest.mark.parametrize("cache_state", ["absent", "outdated", "warm"])
def test_check_preserves_entire_fixture(
    tmp_path: Path, tiny_builder: tuple[Path, Path, Callable],
    manifest_state: str, cache_state: str, capsys: pytest.CaptureFixture[str],
) -> None:
    """Both failed and successful checks leave every byte and metadata field intact."""
    output, cache, _ = tiny_builder
    digest = hashlib.sha256(_DATA).hexdigest()
    if manifest_state != "absent":
        for name, manifest in _manifests(digest):
            if manifest_state == "stale" and name == _NAMES[0]:
                manifest["input_sha256"] = "different"
            orchestrator.write_yaml(manifest, output / name)
    if cache_state != "absent":
        cache.parent.mkdir(parents=True, exist_ok=True)
        stat = (tmp_path / "input.bin").stat()
        cache.write_text(json.dumps({"input.bin": {
            "size_bytes": stat.st_size,
            "mtime_ns": stat.st_mtime_ns if cache_state == "warm" else 0,
            "sha256": digest if cache_state == "warm" else "outdated",
        }}))
    before = _snapshot(tmp_path)
    assert orchestrator.main() == (0 if manifest_state == "fresh" else 1)
    captured = capsys.readouterr().out
    if manifest_state == "absent":
        assert "CANNOT CHECK" in captured
    assert _snapshot(tmp_path) == before


def test_absent_manifests_fail_before_assembly(
    tiny_builder: tuple[Path, Path, Callable], monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An absent prerequisite is reported before costly input hashing starts."""
    def unexpected_assembly() -> tuple[tuple[str, dict], ...]:
        raise AssertionError("A check with no local manifests must not assemble or hash inputs")

    monkeypatch.setattr(orchestrator, "build_all", unexpected_assembly)
    assert orchestrator.main() == 1
    assert "CANNOT CHECK" in capsys.readouterr().out


def test_check_does_not_disable_later_build_caching(
    tmp_path: Path, tiny_builder: tuple[Path, Path, Callable],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A normal build after check still publishes manifests and a real hash cache."""
    output, cache, _ = tiny_builder
    assert orchestrator.main() == 1
    assert not cache.exists()
    monkeypatch.setattr(sys, "argv", ["build_provenance_manifest.py", "--output-dir", str(output)])
    assert orchestrator.main() == 0
    assert json.loads(cache.read_text())["input.bin"]["sha256"] == hashlib.sha256(_DATA).hexdigest()
    assert all((output / name).is_file() for name in _NAMES)


def test_failed_check_restores_build_cache_policy(
    tiny_builder: tuple[Path, Path, Callable], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An assembly error cannot leak read-only policy into subsequent builds."""
    output, cache, assemble = tiny_builder
    orchestrator.write_yaml({}, output / _NAMES[0])

    def failing_assembly() -> tuple[tuple[str, dict], ...]:
        assemble()
        raise ValueError("synthetic assembly error")

    monkeypatch.setattr(orchestrator, "build_all", failing_assembly)
    with pytest.raises(ValueError, match="synthetic assembly error"):
        orchestrator.main()
    assert not cache.exists()
    monkeypatch.setattr(orchestrator, "build_all", assemble)
    monkeypatch.setattr(sys, "argv", ["build_provenance_manifest.py", "--output-dir", str(output)])
    assert orchestrator.main() == 0
    assert cache.is_file()
