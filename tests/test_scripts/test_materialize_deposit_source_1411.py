"""#1411/#1415/#1416/#1417: real transfers and adversarial publication/hash/cleanup boundaries."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from scripts.adhoc import materialize_deposit_source_1411 as materializer

HELPER = Path(__file__).resolve().parents[2] / "scripts/adhoc/materialize_deposit_source_1411.sh"


@pytest.fixture
def case(tmp_path: Path) -> dict:
    payload = b"ingredient,concentration\nfixture,1\n"
    source = tmp_path / "source.csv"
    source.write_bytes(payload)
    temporary = tmp_path / "private-transfers"
    temporary.mkdir()
    parent = tmp_path / "acquired"
    parent.mkdir()
    return {"source": source, "payload": payload, "temporary": temporary,
            "destination": parent / "file with spaces.csv",
            "sha": hashlib.sha256(payload).hexdigest(), "size": len(payload)}


def run(case: dict, *, uri: str | None = None, digest: str | None = None,
        size: int | None = None, allow_file: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(HELPER), str(case["destination"]), str(case["temporary"]),
         digest or case["sha"], str(case["size"] if size is None else size),
         *(["--allow-file-uri"] if allow_file else [])],
        input=(uri or case["source"].as_uri()) + "\n", text=True, capture_output=True,
        check=False, env=case.get("env"),
    )


def test_success_checks_bytes_and_preserves_source(case: dict) -> None:
    before = case["source"].stat()
    result = run(case)
    assert result.returncode == 0, result.stderr
    assert case["destination"].read_bytes() == case["payload"]
    assert case["source"].read_bytes() == case["payload"]
    after = case["source"].stat()
    assert (before.st_ino, before.st_size, before.st_mtime_ns) == (
        after.st_ino, after.st_size, after.st_mtime_ns)
    retained = list(case["temporary"].iterdir())
    assert len(retained) == 1 and retained[0].read_bytes() == case["payload"]
    assert retained[0].stat().st_ino == case["destination"].stat().st_ino
    assert case["sha"] in result.stdout
    assert case["source"].as_uri() not in result.stdout + result.stderr


@pytest.mark.parametrize("kind", ["file", "directory", "symlink"])
def test_existing_destination_is_never_overwritten(case: dict, kind: str) -> None:
    dest = case["destination"]
    if kind == "file":
        dest.write_bytes(b"retained")
    elif kind == "directory":
        dest.mkdir()
    else:
        dest.symlink_to(case["source"])
    before = dest.lstat()
    result = run(case)
    assert result.returncode == 1
    assert (before.st_ino, before.st_mtime_ns) == (dest.lstat().st_ino, dest.lstat().st_mtime_ns)
    assert list(case["temporary"].iterdir()) == []
    if kind == "file":
        assert dest.read_bytes() == b"retained"
    elif kind == "directory":
        assert list(dest.iterdir()) == []
    else:
        assert dest.is_symlink()


@pytest.mark.parametrize("kind", ["sha", "size", "transport"])
def test_failure_retains_private_evidence_without_publishing(case: dict, kind: str) -> None:
    kwargs: dict[str, Any] = {"digest": "0" * 64} if kind == "sha" else (
        {"size": case["size"] + 1} if kind == "size" else
        {"uri": (case["source"].parent / "absent.csv").as_uri()})
    result = run(case, **kwargs)
    assert result.returncode == 1
    assert not case["destination"].exists()
    retained = list(case["temporary"].iterdir())
    assert len(retained) == 1 and retained[0].is_file()
    assert str(retained[0]) in result.stderr
    if kind != "transport":
        assert retained[0].read_bytes() == case["payload"]


def test_symlink_parent_refuses_before_transfer(case: dict) -> None:
    real = case["destination"].parent / "real"
    real.mkdir()
    link = case["destination"].parent / "alias"
    link.symlink_to(real, target_is_directory=True)
    case["destination"] = link / "file.csv"
    result = run(case)
    assert result.returncode == 1
    assert list(real.iterdir()) == []
    assert list(case["temporary"].iterdir()) == []


@pytest.mark.parametrize("uri", ["http://example.invalid/file", 'https://example.invalid/"secret'])
def test_unsafe_uri_refuses_without_echoing_it(case: dict, uri: str) -> None:
    result = run(case, uri=uri)
    assert result.returncode == 1
    assert uri not in result.stdout + result.stderr
    assert list(case["temporary"].iterdir()) == []


def acquire(case: dict) -> dict:
    return materializer.materialize(case["destination"], case["temporary"], case["sha"],
                                    case["size"], case["source"].as_uri(), allow_file=True)


def test_parent_replacement_at_publication_cannot_redirect_payload(
    case: dict, monkeypatch: pytest.MonkeyPatch,
) -> None:
    native = os.link
    parent = case["destination"].parent
    moved = parent.with_name("retained-parent")
    foreign = parent.with_name("foreign-parent")
    foreign.mkdir()
    triggered = False

    def replacing_link(source, target, **kwargs):
        nonlocal triggered
        triggered = True
        parent.rename(moved)
        parent.symlink_to(foreign, target_is_directory=True)
        return native(source, target, **kwargs)

    monkeypatch.setattr(materializer.os, "link", replacing_link)
    with pytest.raises(materializer.AcquisitionError):
        acquire(case)
    assert triggered
    assert list(foreign.iterdir()) == []
    retained = list(moved.iterdir())
    assert len(retained) == 1 and retained[0].read_bytes() == case["payload"]


def test_same_size_mutation_after_hash_cannot_publish_changed_bytes(
    case: dict, monkeypatch: pytest.MonkeyPatch,
) -> None:
    native = materializer.staging._hash
    triggered = False

    def mutating_hash(stream, size):
        nonlocal triggered
        digest = native(stream, size)
        triggered = True
        stream.seek(0)
        stream.write(b"X")
        stream.flush()
        return digest

    monkeypatch.setattr(materializer.staging, "_hash", mutating_hash)
    with pytest.raises(materializer.AcquisitionError):
        acquire(case)
    assert triggered
    assert not case["destination"].exists()


def test_cleanup_never_deletes_foreign_replacement_entry(
    case: dict, monkeypatch: pytest.MonkeyPatch,
) -> None:
    native = os.link
    private = case["temporary"]
    moved = private.with_name("retained-private")
    triggered = False

    def replacing_link(source, target, **kwargs):
        nonlocal triggered
        result = native(source, target, **kwargs)
        triggered = True
        private.rename(moved)
        private.mkdir()
        (private / source).write_bytes(b"foreign sentinel")
        return result

    monkeypatch.setattr(materializer.os, "link", replacing_link)
    with pytest.raises(materializer.AcquisitionError):
        acquire(case)
    assert triggered
    foreign = list(private.iterdir())
    assert len(foreign) == 1
    assert foreign[0].read_bytes() == b"foreign sentinel"


def test_ambient_curl_config_cannot_trace_transfer_url(case: dict) -> None:
    config = case["source"].parent / "curl-config"
    config.mkdir()
    trace = config / "unexpected-trace.txt"
    (config / ".curlrc").write_text('trace-ascii = "' + str(trace) + '"\n')
    case["env"] = {**os.environ, "CURL_HOME": str(config)}
    result = run(case)
    assert result.returncode == 0
    assert not trace.exists()


DELETING_CALLS = ("unlink", "remove", "rename", "replace", "rmdir", "truncate", "ftruncate")


@pytest.fixture
def deletion_guard(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Record any deletion-capable call the materializer makes (#1416, #1417 F7)."""
    calls: list[str] = []
    for name in DELETING_CALLS:
        native = getattr(os, name)

        def guarded(*args, _name=name, _native=native, **kwargs):
            calls.append(_name)
            return _native(*args, **kwargs)

        monkeypatch.setattr(materializer.os, name, guarded)
    return calls


def test_success_retains_private_link_without_deleting(case: dict, deletion_guard: list[str]) -> None:
    """Success keeps the private hard link; no entry is unlinked, renamed or truncated."""
    result = acquire(case)
    assert deletion_guard == []
    assert result["sha256"] == case["sha"]
    retained = list(case["temporary"].iterdir())
    assert len(retained) == 1
    assert retained[0].read_bytes() == case["payload"]
    assert retained[0].stat().st_ino == case["destination"].stat().st_ino


def test_postpublication_failure_retains_links_without_deleting(
    case: dict, monkeypatch: pytest.MonkeyPatch, deletion_guard: list[str],
) -> None:
    """A failed postpublication check keeps both entries and deletes nothing."""
    native_verify = materializer.staging._verify_open
    checks = 0

    def failing_final_verify(*args, **kwargs):
        nonlocal checks
        result = native_verify(*args, **kwargs)
        checks += 1
        if checks == 2:
            raise ValueError("Controlled postpublication verification failure")
        return result

    monkeypatch.setattr(materializer.staging, "_verify_open", failing_final_verify)
    with pytest.raises(materializer.AcquisitionError, match="postpublication"):
        acquire(case)
    assert checks == 2
    assert deletion_guard == []
    assert case["destination"].read_bytes() == case["payload"]
    retained = list(case["temporary"].iterdir())
    assert len(retained) == 1 and retained[0].read_bytes() == case["payload"]


def test_private_entry_swap_in_same_directory_is_detected(
    case: dict, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Replacing the private entry (not its directory) after linking must fail (#1417 F7)."""
    native = os.link
    triggered = False

    def swapping_link(source, target, **kwargs):
        nonlocal triggered
        result = native(source, target, **kwargs)
        triggered = True
        private = case["temporary"]
        (private / source).rename(private / (source + ".moved"))
        (private / source).write_bytes(b"foreign sentinel")
        return result

    monkeypatch.setattr(materializer.os, "link", swapping_link)
    with pytest.raises(materializer.AcquisitionError, match="Private transfer entry changed"):
        acquire(case)
    assert triggered


def test_file_uri_requires_explicit_opt_in(case: dict) -> None:
    """Production transfers are HTTPS-only; local file input needs a flag (#1417 F5)."""
    result = run(case, allow_file=False)
    assert result.returncode == 1
    assert not case["destination"].exists()
    assert list(case["temporary"].iterdir()) == []
    assert case["source"].as_uri() not in result.stdout + result.stderr


def test_transfer_is_bounded_by_expected_size(case: dict) -> None:
    """curl must stop at the pinned size instead of filling the private filesystem (#1417 F1)."""
    big = case["source"].parent / "big.bin"
    big.write_bytes(b"x" * 1_000_000)
    result = run(case, uri=big.as_uri())
    assert result.returncode == 1
    assert not case["destination"].exists()
    retained = list(case["temporary"].iterdir())
    assert len(retained) == 1
    assert retained[0].stat().st_size <= case["size"]
    assert "curl exit 63" in result.stderr


def test_url_globbing_is_disabled(case: dict) -> None:
    """Brace or bracket patterns must not fan out into several concatenated requests (#1417 F2)."""
    parts = [case["source"].parent / f"s{index}.csv" for index in (1, 2)]
    for part in parts:
        part.write_bytes(case["payload"])
    joined = case["payload"] * 2
    case["size"] = len(joined)
    uri = case["source"].parent.as_uri() + "/s{1,2}.csv"
    result = run(case, uri=uri, digest=hashlib.sha256(joined).hexdigest())
    assert result.returncode == 1
    assert not case["destination"].exists()


def test_curl_arguments_disable_rc_first_and_bound_the_transfer() -> None:
    """Static contract for the transport argv (#1415, #1417 F1/F2/F5)."""
    argv = materializer.curl_argv(expected_size=10, allow_file=False)
    assert argv[:2] == ["curl", "--disable"]
    assert "--globoff" in argv
    assert argv[argv.index("--max-filesize") + 1] == "10"
    assert argv[argv.index("--proto") + 1] == "=https"
    assert argv[argv.index("--proto-redir") + 1] == "=https"
    assert "--connect-timeout" in argv and "--speed-time" in argv
    assert int(argv[argv.index("--max-time") + 1]) >= 600  # #1419 F9: bound total duration
    assert "=https,file" in materializer.curl_argv(expected_size=10, allow_file=True)
