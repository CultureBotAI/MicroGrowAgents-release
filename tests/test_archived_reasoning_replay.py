"""Archived record acquisition and preservation regressions for #1160."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

# The replay renders with the frozen core, so the expected bytes are built with it too
# (#1781): the live reasoning-trace module has changed since the archived record.
from microgrowagents.analysis import archived_reasoning_core as rt
from microgrowagents.analysis import archived_reasoning_replay, reasoning_trace
from tests.file_preservation import unchanged_fields


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def replay_case(tmp_path: Path) -> dict[str, Any]:
    """Small literal source with a top-level trap and unused private sentinels."""
    manifests = []
    source = ["raise RuntimeError('builder must never execute')",
              "INFERRED_MODEL_FEB_2026 = {}", "INFERRED_MODEL_MAY_2026 = {}"]
    for number in range(3):
        claim = {"claim_id": f"claim:{number}", "claim_text": "Synthetic observation.",
                 "status": "SUPPORTED", "expert_priors": [{"source": "UNUSED_PRIVATE_SENTINEL"}],
                 "reviewed_by": "UNUSED_PRIVATE_SENTINEL", "evidence": []}
        activity = {"activity_id": f"act:{number}", "label": "Synthetic step",
                    "activity_type": "INTERPRETATION", "determinism": "HUMAN_JUDGEMENT",
                    "was_associated_with": ["UNUSED_PRIVATE_SENTINEL"],
                    "nondeterminism": {"human_decision": {"decision": "APPROVED",
                                                          "person": "UNUSED_PRIVATE_SENTINEL"}}}
        claims = [] if number == 0 else [claim]
        manifests.append({"round_id": f"DBTL{number}", "round": {"round_number": number},
                          "claims": claims, "activities": [activity]})
        args = ", ".join(repr(activity[k]) for k in
                         ("activity_id", "label", "activity_type", "determinism"))
        source.extend([f"def build_round{number}():", "    activities = []",
                       "    A = activities.append", f"    claims = {claims!r}",
                       f"    A(activity({args}, was_associated_with={activity['was_associated_with']!r}, "
                       f"nondeterminism={activity['nondeterminism']!r}))",
                       f"    return assemble(round_id='DBTL{number}', round_meta={{'round_number': {number}}}, "
                       "claims=claims, activities=activities)"])
    builder = tmp_path / "builder.py"
    builder.write_text("\n".join(source) + "\n")
    trace = rt.build_reasoning_trace(manifests)
    summary = rt.summarize(trace)
    outputs = {"reasoning_trace.json": (json.dumps(rt.render_json(trace, summary), indent=2) + "\n").encode(),
               "reasoning_trace.md": rt.render_markdown(trace, summary).encode()}
    contract = {"schema_version": 1, "record_id": "synthetic-test",
                "source": {"revision": "1" * 40, "builder_path": "builder.py",
                           "builder_sha256": digest(builder.read_bytes()),
                           "reasoning_core_sha256": digest(Path(rt.__file__).read_bytes())},
                "round_counts": [{"round_number": n, "claims": int(n > 0), "generative_steps": 1}
                                 for n in range(3)],
                "outputs": {name: {"sha256": digest(data), "size_bytes": len(data)}
                            for name, data in outputs.items()}}
    contract_path = tmp_path / "contract.json"
    contract_path.write_text(json.dumps(contract))
    return {"builder": builder, "contract": contract, "contract_path": contract_path,
            "output_dir": tmp_path / "new" / "record", "outputs": outputs}


def test_the_frozen_core_is_the_one_the_archived_record_pins():
    """The copy is never edited: its bytes are what the tracked contract pins (#1781)."""
    root = Path(__file__).resolve().parents[1]
    contract = json.loads((root / "provenance/reproduction/archived_reasoning_record.json").read_text())
    frozen = Path(archived_reasoning_replay.__file__).with_name(archived_reasoning_replay.ARCHIVED_CORE)
    assert Path(rt.__file__) == frozen
    assert digest(frozen.read_bytes()) == contract["source"]["reasoning_core_sha256"]


def test_the_replay_never_calls_the_live_module(replay_case: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """The live module may change freely: the replay renders with the frozen copy only."""
    def refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("the archived replay called the live reasoning-trace module")

    for name in ("build_reasoning_trace", "summarize", "render_json", "render_markdown",
                 "extract_generative_steps", "extract_claims"):
        monkeypatch.setattr(reasoning_trace, name, refuse)
    archived_reasoning_replay.replay(replay_case["contract_path"], replay_case["output_dir"],
                                     builder_source=replay_case["builder"])
    for name, expected in replay_case["outputs"].items():
        assert (replay_case["output_dir"] / name).read_bytes() == expected


def test_the_live_module_differs_from_the_frozen_copy_and_would_be_refused(replay_case: dict[str, Any]) -> None:
    """A contract that pinned the live module's bytes is refused: the replay hashes the copy."""
    live = Path(reasoning_trace.__file__)
    assert live.name == "reasoning_trace.py" and live != Path(rt.__file__)
    contract = replay_case["contract"]
    contract["source"]["reasoning_core_sha256"] = digest(live.read_bytes())
    replay_case["contract_path"].write_text(json.dumps(contract))
    with pytest.raises(ValueError, match="Installed reasoning core hash mismatch"):
        archived_reasoning_replay.replay(replay_case["contract_path"], replay_case["output_dir"],
                                         builder_source=replay_case["builder"])
    assert not replay_case["output_dir"].parent.exists()


def test_a_missing_frozen_copy_is_named_in_the_refusal(replay_case: dict[str, Any],
                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(archived_reasoning_replay, "ARCHIVED_CORE", "no_such_core.py")
    with pytest.raises(ValueError, match="Archived reasoning core is missing: no_such_core.py"):
        archived_reasoning_replay.replay(replay_case["contract_path"], replay_case["output_dir"],
                                         builder_source=replay_case["builder"])
    assert not replay_case["output_dir"].parent.exists()


def run_cli(case: dict[str, Any], *extra: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([sys.executable, "-m", "microgrowagents.analysis.archived_reasoning_replay",
                           "--contract", str(case["contract_path"]), "--output-dir", str(case["output_dir"]),
                           *extra], env=env, text=True, capture_output=True, check=False)


def test_explicit_source_replays_without_executing_builder(replay_case: dict[str, Any]) -> None:
    before = replay_case["builder"].read_bytes()
    result = run_cli(replay_case, "--builder-source", str(replay_case["builder"]))
    assert result.returncode == 0, result.stderr
    for name, expected in replay_case["outputs"].items():
        assert (replay_case["output_dir"] / name).read_bytes() == expected
    receipt = json.loads((replay_case["output_dir"] / "REPLAY_RECEIPT.json").read_text())
    assert receipt["original_yaml_recovered"] is False
    assert receipt["historical_invocation_proven"] is False
    assert receipt["input_kind"] == "reconstructed_selected_fields"
    assert replay_case["builder"].read_bytes() == before
    assert "UNUSED_PRIVATE_SENTINEL" not in "".join(p.read_text() for p in replay_case["output_dir"].iterdir())


@pytest.mark.parametrize("mutation", ["builder", "core", "output", "counts"])
def test_mismatch_refuses_before_destination_creation(replay_case: dict[str, Any], mutation: str) -> None:
    contract = replay_case["contract"]
    if mutation == "builder":
        replay_case["builder"].write_text(replay_case["builder"].read_text() + "# changed\n")
    elif mutation == "core":
        contract["source"]["reasoning_core_sha256"] = "0" * 64
    elif mutation == "output":
        contract["outputs"]["reasoning_trace.json"]["sha256"] = "0" * 64
    else:
        contract["round_counts"][0]["claims"] = 99
    replay_case["contract_path"].write_text(json.dumps(contract))
    result = run_cli(replay_case, "--builder-source", str(replay_case["builder"]))
    assert result.returncode != 0
    assert not replay_case["output_dir"].parent.exists()


@pytest.mark.parametrize("kind", ["directory", "file", "leaf_link", "dangling_link", "parent_link"])
def test_existing_or_linked_destination_preserved(replay_case: dict[str, Any], kind: str) -> None:
    output = replay_case["output_dir"]
    output.parent.mkdir()
    target = output.parent / "target"
    target.mkdir()
    sentinel = target / "retained.txt"
    sentinel.write_text("untouched")
    if kind == "directory":
        output.mkdir()
        (output / "retained.txt").write_text("original")
    elif kind == "file":
        output.write_text("original")
    elif kind == "leaf_link":
        output.symlink_to(target, target_is_directory=True)
    elif kind == "dangling_link":
        output.symlink_to(target / "missing")
    else:
        link = output.parent / "linked"
        link.symlink_to(target, target_is_directory=True)
        replay_case["output_dir"] = link / "new"
    destination = output.parent / "linked" if kind == "parent_link" else output
    destination_before = (unchanged_fields(destination.lstat()),
                          os.readlink(destination) if destination.is_symlink() else None)
    listing_before = sorted(p.name for p in destination.iterdir()) if kind == "directory" else None
    retained = output / "retained.txt" if kind == "directory" else output if kind == "file" else None
    retained_before = unchanged_fields(retained.lstat()) if retained is not None else None
    before = unchanged_fields(sentinel.lstat())
    result = run_cli(replay_case, "--builder-source", str(replay_case["builder"]))
    assert result.returncode != 0
    assert (unchanged_fields(destination.lstat()),
            os.readlink(destination) if destination.is_symlink() else None) == destination_before
    if kind == "directory":
        assert sorted(p.name for p in destination.iterdir()) == listing_before
    assert unchanged_fields(sentinel.lstat()) == before
    assert sentinel.read_text() == "untouched"
    assert sorted(p.name for p in target.iterdir()) == ["retained.txt"]
    if retained is not None:
        assert unchanged_fields(retained.lstat()) == retained_before
        assert retained.read_text() == "original"


@pytest.mark.parametrize("expression", ["make_claims()", "UNKNOWN", "{**{}}", "[x for x in [1] if x]",
                                        "[x for x in make_values()]", "f'{make_value()}'"])
def test_selected_unknown_expression_refuses(replay_case: dict[str, Any], expression: str) -> None:
    source = replay_case["builder"].read_text().replace("    claims = []", f"    claims = {expression}", 1)
    replay_case["builder"].write_text(source)
    replay_case["contract"]["source"]["builder_sha256"] = digest(source.encode())
    replay_case["contract_path"].write_text(json.dumps(replay_case["contract"]))
    result = run_cli(replay_case, "--builder-source", str(replay_case["builder"]))
    assert result.returncode != 0
    assert "unsupported" in result.stderr.lower() or "unbound" in result.stderr.lower()
    assert not replay_case["output_dir"].parent.exists()


def test_minimal_projection_strips_all_unconsumed_identity(replay_case: dict[str, Any]) -> None:
    from microgrowagents.analysis.archived_reasoning_replay import selected_manifests

    projected = selected_manifests(replay_case["builder"].read_bytes())
    assert "UNUSED_PRIVATE_SENTINEL" not in json.dumps(projected)
    assert projected[1]["claims"][0]["expert_priors"] == [{}]
    assert projected[1]["activities"][0]["nondeterminism"] == {"llm_invocation": {
        "inferred_model": {"model_id": None, "confidence": None},
        "human_review": {"decision": "APPROVED"}}}


def make_repository(case: dict[str, Any], tmp_path: Path) -> Path:
    repository = tmp_path / "repository"
    repository.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(["git", "init", "-q", str(repository)], env=env, check=True)
    (repository / "builder.py").write_bytes(case["builder"].read_bytes())
    subprocess.run(["git", "-C", str(repository), "add", "builder.py"], env=env, check=True)
    subprocess.run(["git", "-C", str(repository), "-c", "user.name=Test", "-c",
                    "user.email=test.invalid", "commit", "-qm", "Synthetic fixture"], env=env, check=True)
    revision = subprocess.check_output(["git", "-C", str(repository), "rev-parse", "HEAD"],
                                       env=env, text=True).strip()
    case["contract"]["source"]["revision"] = revision
    case["contract_path"].write_text(json.dumps(case["contract"]))
    return repository


def test_real_git_object_acquisition_ignores_inherited_git_directory(
    replay_case: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = make_repository(replay_case, tmp_path)
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "absent-git"))
    result = run_cli(replay_case, "--repository", str(repository))
    assert result.returncode == 0, result.stderr
    assert (replay_case["output_dir"] / "reasoning_trace.json").read_bytes() == replay_case["outputs"]["reasoning_trace.json"]


def test_missing_object_refuses_without_fetch(replay_case: dict[str, Any], tmp_path: Path) -> None:
    repository = make_repository(replay_case, tmp_path)
    replay_case["contract"]["source"]["revision"] = "2" * 40
    replay_case["contract_path"].write_text(json.dumps(replay_case["contract"]))
    result = run_cli(replay_case, "--repository", str(repository))
    assert result.returncode != 0
    assert "git fetch" in result.stderr
    assert not (repository / ".git" / "FETCH_HEAD").exists()
    assert not replay_case["output_dir"].parent.exists()


@pytest.mark.parametrize("mutation", ["claims.append({})", "claims += [{}]", "A({})"])
def test_selected_section_mutation_refuses(replay_case: dict[str, Any], mutation: str) -> None:
    from microgrowagents.analysis.archived_reasoning_replay import selected_manifests

    source = replay_case["builder"].read_text().replace("    return assemble(", f"    {mutation}\n    return assemble(", 1)
    with pytest.raises(ValueError, match="Unsupported"):
        selected_manifests(source.encode())


def test_parent_move_during_publication_refuses_and_retains_files(
    replay_case: dict[str, Any], monkeypatch: pytest.MonkeyPatch,
) -> None:
    from microgrowagents.analysis.archived_reasoning_replay import replay

    output = replay_case["output_dir"]
    parent = output.parent
    moved = parent.with_name("retained-after-move")
    original_fsync = os.fsync
    changed = False

    def move_after_write(descriptor: int) -> None:
        nonlocal changed
        original_fsync(descriptor)
        if not changed:
            changed = True
            parent.rename(moved)
            parent.symlink_to(moved, target_is_directory=True)

    monkeypatch.setattr(os, "fsync", move_after_write)
    with pytest.raises((OSError, ValueError)):
        replay(replay_case["contract_path"], output, builder_source=replay_case["builder"])
    assert changed
    stages = list(moved.glob(".archived-record-*"))
    assert len(stages) == 1
    assert (stages[0] / "reasoning_trace.json").read_bytes() == replay_case["outputs"]["reasoning_trace.json"]
    assert parent.is_symlink()
    assert not output.exists()


def test_parent_traversal_refuses(replay_case: dict[str, Any]) -> None:
    replay_case["output_dir"] = replay_case["output_dir"].parent / ".." / "escape"
    result = run_cli(replay_case, "--builder-source", str(replay_case["builder"]))
    assert result.returncode != 0
    assert "Parent traversal" in result.stderr


@pytest.mark.parametrize("mutation", [
    "claims[0]['claim_text'] = 'Changed'",
    "alias = claims\n    alias[0]['claim_text'] = 'Changed'",
    "alias = activities\n    alias.append({})",
    "alias = A\n    alias({})",
])
def test_selected_name_alias_or_subscript_refuses(replay_case: dict[str, Any], mutation: str) -> None:
    """Issue #1164: silently ignoring later edits is not literal reconstruction."""
    from microgrowagents.analysis.archived_reasoning_replay import selected_manifests

    source = replay_case["builder"].read_text().replace("    return assemble(", f"    {mutation}\n    return assemble(", 1)
    with pytest.raises(ValueError, match="Unsupported"):
        selected_manifests(source.encode())


def test_annotated_nonempty_round0_claims_refuse_before_output(replay_case: dict[str, Any]) -> None:
    """Annotated claims must not be silently omitted from the zero-claim round."""
    source = replay_case["builder"].read_text().replace(
        "    claims = []",
        "    claims: list = [{'claim_id': 'new:0', 'claim_text': 'Synthetic nonempty claim.'}]", 1,
    )
    replay_case["builder"].write_text(source)
    replay_case["contract"]["source"]["builder_sha256"] = digest(source.encode())
    replay_case["contract_path"].write_text(json.dumps(replay_case["contract"]))
    result = run_cli(replay_case, "--builder-source", str(replay_case["builder"]))
    assert result.returncode != 0
    assert "Unsupported annotated claims" in result.stderr
    assert not replay_case["output_dir"].parent.exists()


def test_destination_substituted_after_mkdir_is_never_adopted(
    replay_case: dict[str, Any], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Issue #1164: a replacement directory must never receive the record files."""
    from microgrowagents.analysis.archived_reasoning_replay import replay

    output = replay_case["output_dir"]
    saved = output.with_name("original-new-directory")
    mkdir = os.mkdir
    substituted = False
    sentinel_before = None

    def replace_after_mkdir(path: Any, mode: int = 0o777, *, dir_fd: int | None = None) -> None:
        nonlocal substituted, sentinel_before
        mkdir(path, mode, dir_fd=dir_fd)
        if str(path) == output.name and dir_fd is not None:
            substituted = True
            os.rename(output, saved)
            mkdir(output)
            (output / "sentinel").write_text("existing competitor bytes")
            sentinel_before = unchanged_fields((output / "sentinel").lstat())

    monkeypatch.setattr(os, "mkdir", replace_after_mkdir)
    try:
        replay(replay_case["contract_path"], output, builder_source=replay_case["builder"])
    except (OSError, ValueError):
        assert substituted
    else:
        assert not substituted, "Adopted another owner's destination directory"
    if substituted:
        assert sorted(p.name for p in output.iterdir()) == ["sentinel"]
        assert unchanged_fields((output / "sentinel").lstat()) == sentinel_before
        assert (output / "sentinel").read_text() == "existing competitor bytes"
    else:
        assert (output / "reasoning_trace.json").read_bytes() == replay_case["outputs"]["reasoning_trace.json"]


@pytest.mark.parametrize("competitor", ["empty", "nonempty", "symlink"])
def test_atomic_publication_preserves_late_competitor(
    replay_case: dict[str, Any], monkeypatch: pytest.MonkeyPatch, competitor: str,
) -> None:
    from microgrowagents.analysis import archived_reasoning_replay as replay_module

    output = replay_case["output_dir"]
    rename = replay_module._rename_exclusively
    before = None
    sentinel_before = None
    link_before = None

    def compete(parent: int, source: str, destination: str) -> None:
        nonlocal before, sentinel_before, link_before
        if competitor == "symlink":
            output.symlink_to(output.with_name("uncreated-target"))
            link_before = os.readlink(output)
        else:
            output.mkdir()
            if competitor == "nonempty":
                (output / "sentinel").write_text("preserved competitor")
                sentinel_before = unchanged_fields((output / "sentinel").lstat())
        before = unchanged_fields(output.lstat())
        rename(parent, source, destination)

    monkeypatch.setattr(replay_module, "_rename_exclusively", compete)
    with pytest.raises(FileExistsError):
        replay_module.replay(replay_case["contract_path"], output, builder_source=replay_case["builder"])
    assert unchanged_fields(output.lstat()) == before
    if competitor == "symlink":
        assert output.is_symlink()
        assert not output.exists()
        assert os.readlink(output) == link_before
    else:
        assert sorted(p.name for p in output.iterdir()) == ([] if competitor == "empty" else ["sentinel"])
        if competitor == "nonempty":
            assert unchanged_fields((output / "sentinel").lstat()) == sentinel_before
            assert (output / "sentinel").read_text() == "preserved competitor"
    stages = list(output.parent.glob(".archived-record-*"))
    assert len(stages) == 1
    for name, data in replay_case["outputs"].items():
        assert (stages[0] / name).read_bytes() == data


def test_unavailable_atomic_publication_retains_stage_and_refuses(
    replay_case: dict[str, Any], monkeypatch: pytest.MonkeyPatch,
) -> None:
    from microgrowagents.analysis import archived_reasoning_replay as replay_module

    monkeypatch.setattr(replay_module.ctypes, "CDLL", lambda *args, **kwargs: object())
    with pytest.raises(OSError, match="Exclusive directory publication unavailable"):
        replay_module.replay(replay_case["contract_path"], replay_case["output_dir"],
                             builder_source=replay_case["builder"])
    assert not replay_case["output_dir"].exists()
    stages = list(replay_case["output_dir"].parent.glob(".archived-record-*"))
    assert len(stages) == 1
    for name, data in replay_case["outputs"].items():
        assert (stages[0] / name).read_bytes() == data
