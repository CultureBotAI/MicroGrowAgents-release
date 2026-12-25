"""#1411/#1413/#1414: exact local staging, resume, descriptor lifetime and archive proof."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import tarfile

import pytest

from scripts.adhoc import stage_deposit_candidate_1411 as staging
from tests.file_preservation import unchanged_fields


COMMIT = "a" * 40
LATER_COMMIT = "b" * 40


def _write(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n")


@pytest.fixture
def case(tmp_path: Path) -> dict:
    root = tmp_path / "sources"
    root.mkdir()
    payloads = {
        "outputs/art/recommendations.csv": b"ingredient,score\nfixture,1\n",
        "data/redacted/index.md": b"Approved fixture view.\n",
        "data/redacted/derivation.json": b'{"fixture":true}\n',
    }
    items = []
    mappings = {}
    for name, content in payloads.items():
        source = root / name
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_bytes(content)
        items.append({
            "repository_path": name, "deposit_path": "repository_files/" + name,
            "sha256": hashlib.sha256(content).hexdigest(), "size_bytes": len(content),
        })
        mappings[name] = {"root": str(root), "relative_path": name,
                          "source_commit": COMMIT, "ownership_evidence": "synthetic fixture"}
    candidate = tmp_path / "candidate.json"
    _write(candidate, {
        "schema_version": 1, "candidate_id": "fixture-candidate", "source_commit": COMMIT,
        "payload_items": items, "excluded_originals": [{"repository_path": "data/private.txt"}],
        "totals": {"file_count": len(items), "uncompressed_size_bytes": sum(map(len, payloads.values()))},
    })
    source_map = tmp_path / "source-map.json"
    _write(source_map, {"schema_version": 1,
                        "candidate_sha256": hashlib.sha256(candidate.read_bytes()).hexdigest(),
                        "files": mappings})
    return {"root": root, "payloads": payloads, "candidate": candidate, "source_map": source_map,
            "destination": tmp_path / "stage", "tmp": tmp_path}


def _stage(case: dict, name: str = "attempt.json", **kwargs):
    return staging.stage(case["candidate"], case["source_map"], case["destination"],
                         case["tmp"] / name, code_commit=COMMIT, **kwargs)


def _preservation(case: dict) -> dict:
    return {name: (content, unchanged_fields((case["root"] / name).lstat()))
            for name, content in case["payloads"].items()}


def test_complete_copy_preserves_sources_and_resume_preserves_staged_files(case):
    before = _preservation(case)
    report = _stage(case)
    assert report["complete"] is True
    assert report["verified_count"] == len(case["payloads"])
    staged = {name: case["destination"] / "repository_files" / name for name in case["payloads"]}
    identities = {name: unchanged_fields(path.stat()) for name, path in staged.items()}
    assert {name: path.read_bytes() for name, path in staged.items()} == case["payloads"]
    assert _preservation(case) == before
    resumed = _stage(case, "resume.json", resume=True)
    assert resumed["complete"] is True
    assert resumed["copied_count"] == 0
    assert {name: unchanged_fields(path.stat()) for name, path in staged.items()} == identities
    assert _preservation(case) == before


def test_canary_keeps_full_candidate_scope_and_explicit_resume_finishes(case):
    names = sorted(case["payloads"])
    first = _stage(case, selected=names[:2])
    assert first["complete"] is False
    assert first["candidate_count"] == 3
    assert first["pending"] == names[2:]
    before = (case["destination"] / "repository_files" / names[0]).stat()
    result = _stage(case, "remaining.json", selected=names[2:], resume=True)
    assert result["complete"] is True
    assert unchanged_fields((case["destination"] / "repository_files" / names[0]).stat()) == unchanged_fields(before)


@pytest.mark.parametrize("kind", ["file", "directory", "symlink", "broken_symlink"])
def test_existing_stage_refuses_without_mutation(case, kind):
    destination = case["destination"]
    other = case["tmp"] / "other"
    other.mkdir()
    sentinel = other / "keep"
    sentinel.write_bytes(b"untouched")
    if kind == "file":
        destination.write_bytes(b"old")
    elif kind == "directory":
        destination.mkdir()
    else:
        destination.symlink_to(other if kind == "symlink" else case["tmp"] / "absent")
    before = unchanged_fields(destination.lstat())
    with pytest.raises((FileExistsError, ValueError)):
        _stage(case)
    assert unchanged_fields(destination.lstat()) == before
    assert sentinel.read_bytes() == b"untouched"


@pytest.mark.parametrize("kind", ["leaf", "parent"])
def test_symlink_sources_are_never_followed(case, kind):
    name = sorted(case["payloads"])[0]
    source = case["root"] / name
    if kind == "leaf":
        moved = source.with_name("retained")
        source.rename(moved)
        source.symlink_to(moved)
    else:
        parent = source.parent
        moved = parent.with_name("retained-parent")
        parent.rename(moved)
        parent.symlink_to(moved, target_is_directory=True)
    with pytest.raises((OSError, ValueError)):
        _stage(case, selected=[name])
    assert not (case["destination"] / "repository_files" / name).exists()


def test_pin_failure_is_partial_and_resumes_without_replacing_completed_files(case):
    names = sorted(case["payloads"])
    damaged = case["root"] / names[-1]
    damaged.write_bytes(b"wrong")
    with pytest.raises(ValueError, match="identity|hash|size"):
        _stage(case)
    first = case["destination"] / "repository_files" / names[0]
    identity = unchanged_fields(first.stat())
    report = json.loads((case["tmp"] / "attempt.json").read_text())
    assert report["complete"] is False
    assert report["status"] == "failed"
    damaged.write_bytes(case["payloads"][names[-1]])
    assert _stage(case, "resume.json", resume=True)["complete"] is True
    assert unchanged_fields(first.stat()) == identity


def test_changed_source_map_or_candidate_cannot_rebind_existing_stage(case):
    _stage(case, selected=[sorted(case["payloads"])[0]])
    source_map = json.loads(case["source_map"].read_text())
    source_map["files"][sorted(case["payloads"])[0]]["ownership_evidence"] = "changed"
    _write(case["source_map"], source_map)
    with pytest.raises(ValueError, match="binding"):
        _stage(case, "changed.json", resume=True)


def test_later_commit_is_recorded_without_rebinding_identical_code(case):
    _stage(case, selected=[sorted(case["payloads"])[0]])
    result = staging.stage(case["candidate"], case["source_map"], case["destination"],
                           case["tmp"] / "later.json", code_commit=LATER_COMMIT, resume=True)
    assert result["initial_code_commit"] == COMMIT
    assert result["code_commit"] == LATER_COMMIT
    assert result["complete"] is True


@pytest.mark.parametrize("kind", ["missing_mapping", "unknown_mapping", "traversal", "absolute", "wrong_candidate"])
def test_invalid_mapping_refuses_before_creating_stage(case, kind):
    value = json.loads(case["source_map"].read_text())
    name = sorted(value["files"])[0]
    if kind == "missing_mapping":
        del value["files"][name]
    elif kind == "unknown_mapping":
        value["files"]["data/private.txt"] = value["files"][name]
    elif kind == "wrong_candidate":
        value["candidate_sha256"] = "0" * 64
    else:
        value["files"][name]["relative_path"] = "../outside" if kind == "traversal" else "/outside"
    _write(case["source_map"], value)
    with pytest.raises(ValueError):
        _stage(case)
    assert not case["destination"].exists()


def test_archive_requires_complete_stage_and_preserves_existing_output(case):
    _stage(case, selected=[sorted(case["payloads"])[0]])
    output = case["tmp"] / "candidate.tar"
    with pytest.raises(ValueError, match="incomplete|missing"):
        staging.archive(case["candidate"], case["source_map"], case["destination"], output,
                        case["tmp"] / "archive-incomplete.json", code_commit=COMMIT)
    assert not output.exists()
    _stage(case, "rest.json", resume=True)
    output.write_bytes(b"caller-owned archive")
    identity = unchanged_fields(output.stat())
    with pytest.raises(FileExistsError):
        staging.archive(case["candidate"], case["source_map"], case["destination"], output,
                        case["tmp"] / "archive-existing.json", code_commit=COMMIT)
    assert output.read_bytes() == b"caller-owned archive"
    assert unchanged_fields(output.stat()) == identity


def test_archive_is_deterministic_regular_explicit_members(case):
    _stage(case)
    archives = [case["tmp"] / "first.tar", case["tmp"] / "second.tar"]
    for output in archives:
        result = staging.archive(case["candidate"], case["source_map"], case["destination"], output,
                                 output.with_suffix(".json"), code_commit=COMMIT)
        assert result["complete"] is True
        assert result["archive_verified"] is True
    assert archives[0].read_bytes() == archives[1].read_bytes()
    with tarfile.open(archives[0], "r:") as stream:
        members = stream.getmembers()
        assert [member.name for member in members] == sorted("repository_files/" + name for name in case["payloads"])
        for member in members:
            assert member.isfile() and not member.issym() and not member.islnk()
            assert (member.uid, member.gid, member.mtime, member.uname, member.gname, member.mode) == (0, 0, 0, "", "", 0o644)
            extracted = stream.extractfile(member)
            assert extracted is not None
            assert extracted.read() == case["payloads"][member.name.removeprefix("repository_files/")]


def _rebind_fixture_map(case):
    mapping = json.loads(case["source_map"].read_text())
    mapping["candidate_sha256"] = hashlib.sha256(case["candidate"].read_bytes()).hexdigest()
    _write(case["source_map"], mapping)


def test_schema_2_candidate_stages_with_the_same_member_contract(case):
    """Candidates from 2026-11-16 on are schema 2; their staging fields are unchanged."""
    candidate = json.loads(case["candidate"].read_text())
    candidate["schema_version"] = 2
    _write(case["candidate"], candidate)
    _rebind_fixture_map(case)
    report = _stage(case)
    assert report["complete"] is True
    assert report["verified_count"] == len(case["payloads"])
    staged = case["destination"] / "repository_files"
    assert {name: (staged / name).read_bytes() for name in case["payloads"]} == case["payloads"]


@pytest.mark.parametrize("kind", ["traversal", "duplicate", "excluded", "destination", "bad_total", "negative_size",
                                  "schema_0", "schema_3", "schema_bool", "schema_missing"])
def test_invalid_candidate_refuses_before_creating_stage(case, kind):
    candidate = json.loads(case["candidate"].read_text())
    row = candidate["payload_items"][0]
    if kind.startswith("schema_"):
        value = {"schema_0": 0, "schema_3": 3, "schema_bool": True}.get(kind)
        if value is None:
            del candidate["schema_version"]
        else:
            candidate["schema_version"] = value
    elif kind == "traversal":
        row["repository_path"] = "../outside"
    elif kind == "duplicate":
        candidate["payload_items"].append(row.copy())
    elif kind == "excluded":
        candidate["excluded_originals"].append({"repository_path": row["repository_path"]})
    elif kind == "destination":
        row["deposit_path"] = "another/" + row["repository_path"]
    elif kind == "bad_total":
        candidate["totals"]["file_count"] = 99
    else:
        row["size_bytes"] = -1
    _write(case["candidate"], candidate)
    _rebind_fixture_map(case)
    with pytest.raises(ValueError):
        _stage(case)
    assert not case["destination"].exists()


def test_duplicate_json_keys_are_not_silently_accepted(case):
    value = case["source_map"].read_text().replace('"schema_version": 1', '"schema_version": 1, "schema_version": 1')
    case["source_map"].write_text(value)
    with pytest.raises(ValueError, match="Duplicate JSON"):
        _stage(case)
    assert not case["destination"].exists()


def test_existing_receipt_refuses_before_stage_or_source_changes(case):
    receipt = case["tmp"] / "attempt.json"
    receipt.write_bytes(b"owned receipt")
    before = unchanged_fields(receipt.stat())
    sources = _preservation(case)
    with pytest.raises(FileExistsError):
        _stage(case)
    assert receipt.read_bytes() == b"owned receipt"
    assert unchanged_fields(receipt.stat()) == before
    assert _preservation(case) == sources
    assert not case["destination"].exists()


def test_resume_rejects_changed_helper_binding(case, monkeypatch):
    _stage(case, selected=[sorted(case["payloads"])[0]])
    hashes = staging._code_hashes()
    hashes["helper_sha256"] = "f" * 64
    monkeypatch.setattr(staging, "_code_hashes", lambda: hashes)
    with pytest.raises(ValueError, match="binding"):
        _stage(case, "changed-code.json", resume=True)


@pytest.mark.parametrize("kind", ["extra", "symlink", "empty_directory", "tamper"])
def test_resume_rejects_unowned_or_changed_staged_payload(case, kind):
    _stage(case)
    root = case["destination"] / "repository_files"
    if kind == "extra":
        (root / "extra").write_bytes(b"unlisted")
    elif kind == "empty_directory":
        (root / "extra").mkdir()
    elif kind == "symlink":
        (root / "extra").symlink_to(case["root"])
    else:
        (root / sorted(case["payloads"])[0]).write_bytes(b"tampered")
    with pytest.raises((OSError, ValueError)):
        _stage(case, "refused.json", resume=True)
    assert json.loads((case["tmp"] / "refused.json").read_text())["complete"] is False


def test_late_competitor_is_preserved_and_private_copy_retained(case, monkeypatch):
    name = sorted(case["payloads"])[0]
    target = case["destination"] / "repository_files" / name
    native = os.link

    def compete(source, destination, **kwargs):
        target.write_bytes(b"competitor")
        return native(source, destination, **kwargs)

    monkeypatch.setattr(staging.os, "link", compete)
    with pytest.raises(FileExistsError):
        _stage(case, selected=[name])
    assert target.read_bytes() == b"competitor"
    scratch = list((case["destination"] / staging.SCRATCH).iterdir())
    assert len(scratch) == 1
    assert scratch[0].read_bytes() == case["payloads"][name]


def test_same_bytes_target_replacement_cannot_be_claimed_as_own_copy(case, monkeypatch):
    name = sorted(case["payloads"])[0]
    target = case["destination"] / "repository_files" / name
    retained = case["tmp"] / "retained-published-copy"
    native = os.link

    def substitute(source, destination, **kwargs):
        native(source, destination, **kwargs)
        target.rename(retained)
        target.write_bytes(case["payloads"][name])

    monkeypatch.setattr(staging.os, "link", substitute)
    with pytest.raises(ValueError, match="identity|published|copy"):
        _stage(case, selected=[name])
    assert target.read_bytes() == retained.read_bytes() == case["payloads"][name]
    assert json.loads((case["tmp"] / "attempt.json").read_text())["complete"] is False


def test_source_mutation_during_copy_is_detected_without_publication(case, monkeypatch):
    name = sorted(case["payloads"])[0]
    source_path = case["root"] / name
    original = staging._copy_stream

    def mutate(source, target, size):
        source_path.write_bytes(b"z" * size)
        return original(source, target, size)

    monkeypatch.setattr(staging, "_copy_stream", mutate)
    with pytest.raises(ValueError, match="hash"):
        _stage(case, selected=[name])
    assert not (case["destination"] / "repository_files" / name).exists()
    assert list((case["destination"] / staging.SCRATCH).iterdir())


def test_stage_replacement_during_copy_is_detected_and_paths_retained(case, monkeypatch):
    name = sorted(case["payloads"])[0]
    original = staging._copy_stream
    retained = case["tmp"] / "retained-stage"

    def replace(source, target, size):
        digest = original(source, target, size)
        case["destination"].rename(retained)
        case["destination"].mkdir()
        (case["destination"] / "keep").write_bytes(b"other owner")
        return digest

    monkeypatch.setattr(staging, "_copy_stream", replace)
    with pytest.raises((OSError, ValueError)):
        _stage(case, selected=[name])
    assert (case["destination"] / "keep").read_bytes() == b"other owner"
    assert list((retained / staging.SCRATCH).iterdir())


@pytest.mark.parametrize("kind", ["source", "parent", "competitor"])
def test_archive_publication_interference_never_reports_success(case, monkeypatch, kind):
    _stage(case)
    parent = case["tmp"] / "archives"
    parent.mkdir()
    output = parent / "candidate.tar"
    receipt = case["tmp"] / "interference.json"
    native = staging.rename_exclusively
    retained = case["tmp"] / "retained"

    def substitute(parent_fd, source, target):
        if kind == "source":
            (parent / source).rename(retained)
            (parent / source).write_bytes(b"unsealed substitution")
        elif kind == "parent":
            parent.rename(retained)
            parent.mkdir()
        else:
            output.write_bytes(b"competing archive")
        return native(parent_fd, source, target)

    monkeypatch.setattr(staging, "rename_exclusively", substitute)
    with pytest.raises((OSError, ValueError)):
        staging.archive(case["candidate"], case["source_map"], case["destination"], output,
                        receipt, code_commit=COMMIT)
    report = json.loads(receipt.read_text())
    assert report["complete"] is False and report["archive_verified"] is False
    if kind == "competitor":
        assert output.read_bytes() == b"competing archive"
    else:
        assert retained.exists()


def test_copy_stream_obeys_small_chunk_bound(case, monkeypatch):
    monkeypatch.setattr(staging, "CHUNK", 3)
    assert _stage(case)["complete"] is True


def test_insufficient_space_prevents_any_payload_copy(case, monkeypatch):
    disk_usage = staging.shutil.disk_usage(case["tmp"])
    monkeypatch.setattr(staging.shutil, "disk_usage", lambda path: type(disk_usage)(100, 99, 1))
    with pytest.raises(ValueError, match="free space"):
        _stage(case)
    assert not (case["destination"] / "repository_files").exists()
    assert json.loads((case["tmp"] / "attempt.json").read_text())["complete"] is False


@pytest.mark.parametrize("limit", [64, 256])
def test_archive_closes_member_descriptors_with_modest_process_limit(case, limit):
    import resource
    import subprocess
    import sys

    if os.environ.get("MGA_DEPOSIT_FD_CHILD") != "1":
        environment = dict(os.environ, MGA_DEPOSIT_FD_CHILD="1")
        result = subprocess.run(
            [sys.executable, "-m", "pytest", str(Path(__file__).absolute()),
             "-k", f"archive_closes_member_descriptors_with_modest_process_limit and {limit}", "-q",
             "--basetemp", str(case["tmp"] / "limited-child")],
            capture_output=True, text=True, env=environment, check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        return

    spec = json.loads(case["candidate"].read_text())
    mapping = json.loads(case["source_map"].read_text())
    for index in range(20):
        name = f"data/deep/group-{index}/tiny.txt"
        path = case["root"] / name
        path.parent.mkdir(parents=True)
        content = f"file {index}\n".encode()
        path.write_bytes(content)
        spec["payload_items"].append({"repository_path": name,
                                      "deposit_path": "repository_files/" + name,
                                      "sha256": hashlib.sha256(content).hexdigest(),
                                      "size_bytes": len(content)})
        mapping["files"][name] = {"root": str(case["root"]), "relative_path": name,
                                   "source_commit": COMMIT, "ownership_evidence": "descriptor fixture"}
    spec["totals"] = {"file_count": len(spec["payload_items"]),
                       "uncompressed_size_bytes": sum(row["size_bytes"] for row in spec["payload_items"])}
    _write(case["candidate"], spec)
    _write(case["source_map"], mapping)
    _rebind_fixture_map(case)
    _stage(case)
    previous = resource.getrlimit(resource.RLIMIT_NOFILE)
    resource.setrlimit(resource.RLIMIT_NOFILE, (limit, previous[1]))
    try:
        result = staging.archive(case["candidate"], case["source_map"], case["destination"],
                                 case["tmp"] / "limited.tar", case["tmp"] / "limited.json",
                                 code_commit=COMMIT)
    finally:
        resource.setrlimit(resource.RLIMIT_NOFILE, previous)
    assert result["complete"] is True
    assert len(result["members"]) == 23


def test_cli_code_commit_ignores_foreign_git_environment(case, monkeypatch):
    import subprocess

    foreign = case["tmp"] / "foreign-repository"
    foreign.mkdir()
    clean_environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    clean_environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    for arguments in (["init", "--quiet"],
                      ["-c", "user.name=Fixture", "-c", "user.email=fixture.invalid",
                       "commit", "--quiet", "--allow-empty", "-m", "Isolated fixture"]):
        subprocess.run(["git", "-C", str(foreign), *arguments], env=clean_environment,
                       capture_output=True, text=True, check=True)
    expected = subprocess.run(["git", "-C", str(Path(staging.__file__).parents[2]),
                               "rev-parse", "HEAD"], env=clean_environment,
                              capture_output=True, text=True, check=True).stdout.strip()
    monkeypatch.setenv("GIT_DIR", str(foreign / ".git"))
    result = staging.main(["stage", "--candidate", str(case["candidate"]),
                           "--source-map", str(case["source_map"]),
                           "--destination", str(case["destination"]),
                           "--receipt", str(case["tmp"] / "cli.json")])
    assert result == 0
    receipt = json.loads((case["tmp"] / "cli.json").read_text())
    assert receipt["code_commit"] == expected
    assert receipt["binding"]["helper_sha256"] == hashlib.sha256(Path(staging.__file__).read_bytes()).hexdigest()


@pytest.mark.parametrize("kind", ["duplicate", "link", "traversal", "missing"])
def test_archive_verifier_rejects_unlisted_or_unsafe_members(case, kind):
    import io

    spec = json.loads(case["candidate"].read_text())
    items = {row["repository_path"]: row for row in spec["payload_items"]}
    output = case["tmp"] / "malformed.tar"
    name = sorted(items)[0]
    with tarfile.open(output, "w") as stream:
        row = items[name]
        member = tarfile.TarInfo(row["deposit_path"] if kind != "traversal" else "../outside")
        member.mode = 0o644
        if kind == "link":
            member.type = tarfile.SYMTYPE
            member.linkname = "/outside"
            stream.addfile(member)
        else:
            member.size = row["size_bytes"]
            stream.addfile(member, io.BytesIO(case["payloads"][name]))
            if kind == "duplicate":
                stream.addfile(member, io.BytesIO(case["payloads"][name]))
    with output.open("rb") as stream, pytest.raises(ValueError):
        staging._verify_tar(stream, items)


def test_archive_cannot_bind_mutated_bytes_after_member_verification(case, monkeypatch):
    _stage(case)
    native = staging._verify_tar
    mutated = False

    def mutate_verified_payload(stream, items):
        nonlocal mutated
        records = native(stream, items)
        if not mutated:
            mutated = True
            stream.seek(0)
            with tarfile.open(fileobj=stream, mode="r:") as parsed:
                offset = parsed.getmembers()[0].offset_data
            stream.seek(offset)
            original = stream.read(1)
            stream.seek(offset)
            stream.write(bytes([original[0] ^ 1]))
            stream.flush()
            os.fsync(stream.fileno())
        return records

    monkeypatch.setattr(staging, "_verify_tar", mutate_verified_payload)
    output = case["tmp"] / "mutated.tar"
    receipt = case["tmp"] / "mutated-archive.json"
    with pytest.raises(ValueError, match="changed|hash|identity|metadata"):
        staging.archive(case["candidate"], case["source_map"], case["destination"], output,
                        receipt, code_commit=COMMIT)
    report = json.loads(receipt.read_text())
    assert report["complete"] is False and report["archive_verified"] is False
    assert mutated is True
    assert list(case["tmp"].glob(".deposit-archive-*.tar")) or output.exists()
