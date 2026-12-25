"""A replay's restore must not lose files when it is cut off (#2253).

On 2026-12-15 a replay ran while the data volume was full. The step's restore deleted
its write target and then copied the backup back; the copy stopped part-way and the
target was left with 18 of its 26 files. Rerunning the step would then have deleted the
backup, the only intact copy.

The restore now copies the backup to a folder beside the target, checks the copy, and
swaps it in by rename. If anything fails, nothing is deleted. From the moment a step's
backup is complete until its targets are restored, the checkout holds a record that the
step is not restored; while any such record exists no replay starts, so nothing can
delete the backup or build on the changed files. Each step also checks free space
before it backs anything up, and a refused step is not recorded as a result.

Real directories under a scratch repository root; the one stand-in is the free-space
query, since a test cannot fill a disk.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import run_provenance_replay as harness  # noqa: E402

TARGET = "outputs/d"
FILES = {"a.txt": "alpha\n", "b.txt": "beta\n", "sub/c.txt": "gamma\n"}


@pytest.fixture
def fake_repo(tmp_path, monkeypatch):
    """A scratch repository root with one write target of three files."""
    for relative, text in FILES.items():
        path = tmp_path / TARGET / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    monkeypatch.setattr(harness, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(harness, "BACKUP_ROOT", tmp_path / "_backups")
    return tmp_path


def _tree(root: Path) -> dict[str, str]:
    return {str(p.relative_to(root)): p.read_text() for p in sorted(root.rglob("*")) if p.is_file()}


def _step(command: str) -> SimpleNamespace:
    return SimpleNamespace(activity_id="act:test", label="test", command=command, comparison_method="BYTEWISE")


def _entities(repo: Path) -> dict:
    path = repo / TARGET / "a.txt"
    return {"ent:a": {"path": f"{TARGET}/a.txt", "sha256": harness.sha256_file(path)}}


def _run(repo: Path, command: str):
    return harness.run_step(_step(command), _entities(repo), {"expected_outputs": ["ent:a"]}, timeout=30, dry_run=False)


def _siblings(repo: Path) -> list[str]:
    return sorted(p.name for p in (repo / "outputs").iterdir())


def _backup_of(repo: Path, activity: str = "act:test") -> Path:
    return harness.step_backup_dir(activity) / TARGET


# --- the restore itself --------------------------------------------------------------


def test_restore_puts_back_changed_removed_and_added_files(fake_repo):
    target, backup = fake_repo / TARGET, fake_repo / "backup"
    harness.shutil.copytree(target, backup)
    (target / "a.txt").write_text("changed\n")
    (target / "b.txt").unlink()
    (target / "stray.txt").write_text("stray\n")
    harness.restore_target(target, backup)
    assert _tree(target) == FILES
    assert _siblings(fake_repo) == ["d"], "no staging or set-aside folder may be left behind"


def test_restore_recreates_a_target_the_command_deleted(fake_repo):
    target, backup = fake_repo / TARGET, fake_repo / "backup"
    harness.shutil.copytree(target, backup)
    harness.shutil.rmtree(target)
    harness.restore_target(target, backup)
    assert _tree(target) == FILES


def test_a_restore_that_cannot_copy_leaves_the_target_as_it_was(fake_repo):
    """The copy fails part-way: nothing in the target is deleted and nothing is left beside it."""
    target, backup = fake_repo / TARGET, fake_repo / "backup"
    harness.shutil.copytree(target, backup)
    (target / "a.txt").write_text("changed by the command\n")
    after_command = _tree(target)
    unreadable = backup / "sub" / "c.txt"
    unreadable.chmod(0)
    try:
        if os.access(unreadable, os.R_OK):
            pytest.skip("this user can read a mode-0 file, so the copy cannot be made to fail")
        with pytest.raises(harness.RestoreFailed):
            harness.restore_target(target, backup)
    finally:
        unreadable.chmod(0o644)
    assert _tree(target) == after_command
    assert _tree(backup) == FILES, "the backup is the intact copy and must not be touched"
    assert _siblings(fake_repo) == ["d"]


def test_a_copy_that_is_not_the_backup_is_not_swapped_in(fake_repo, monkeypatch):
    """A copy that returns without error but is short (a full disk can do this) is refused."""
    target, backup = fake_repo / TARGET, fake_repo / "backup"
    harness.shutil.copytree(target, backup)
    real_copytree = harness.shutil.copytree

    def short_copy(source, destination, *args, **kwargs):
        result = real_copytree(source, destination, *args, **kwargs)
        if Path(source) == backup:  # copytree calls itself for subfolders; act once, at the top
            (Path(destination) / "b.txt").write_text("")  # an empty file, as on 2026-12-15
        return result

    monkeypatch.setattr(harness.shutil, "copytree", short_copy)
    with pytest.raises(harness.RestoreFailed, match=r"at b\.txt"):
        harness.restore_target(target, backup)
    assert _tree(target) == FILES
    assert _siblings(fake_repo) == ["d"]


def test_a_set_aside_folder_that_cannot_be_removed_is_reported(fake_repo, monkeypatch, capsys):
    """The restore succeeded; the leftover holds post-replay files and must not be silent."""
    target, backup = fake_repo / TARGET, fake_repo / "backup"
    harness.shutil.copytree(target, backup)
    (target / "a.txt").write_text("changed\n")
    real_rmtree = harness.shutil.rmtree

    def refuse_the_set_aside(path, *args, **kwargs):
        if ".mga-replaced-" in str(path):
            raise OSError("directory not empty")
        return real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(harness.shutil, "rmtree", refuse_the_set_aside)
    harness.restore_target(target, backup)
    assert _tree(target) == FILES
    leftover = [name for name in _siblings(fake_repo) if name != "d"]
    assert len(leftover) == 1 and leftover[0] in capsys.readouterr().err
    monkeypatch.undo()
    (target / "a.txt").write_text("changed again\n")
    harness.restore_target(target, backup)  # a second restore is not blocked by the leftover
    assert _tree(target) == FILES


def test_a_target_that_was_a_link_has_its_real_folder_restored(fake_repo):
    """Resolved once, when the step backs the target up; the link itself is kept."""
    real = fake_repo / "elsewhere" / "d"
    real.parent.mkdir()
    (fake_repo / TARGET).rename(real)
    (fake_repo / TARGET).symlink_to(real, target_is_directory=True)
    _run(fake_repo, f"printf changed > {TARGET}/b.txt && printf stray > {TARGET}/stray.txt")
    assert (fake_repo / TARGET).is_symlink() and (fake_repo / TARGET).resolve() == real.resolve()
    assert _tree(real) == FILES
    assert sorted(p.name for p in real.parent.iterdir()) == ["d"]


def test_a_link_the_command_put_in_place_of_its_target_is_replaced_not_followed(fake_repo):
    """The restore must not touch what the link points to: that is outside the write target."""
    victim = fake_repo / "victim"
    victim.mkdir()
    (victim / "keep.txt").write_text("keep\n")
    _run(fake_repo, f"rm -rf {TARGET} && ln -s {victim} {TARGET}")
    assert not (fake_repo / TARGET).is_symlink()
    assert _tree(fake_repo / TARGET) == FILES
    assert _tree(victim) == {"keep.txt": "keep\n"}
    assert _siblings(fake_repo) == ["d"]


def test_a_copy_of_the_right_size_and_wrong_bytes_is_not_swapped_in(fake_repo, monkeypatch):
    target, backup = fake_repo / TARGET, fake_repo / "backup"
    harness.shutil.copytree(target, backup)
    real_copytree = harness.shutil.copytree

    def corrupt_copy(source, destination, *args, **kwargs):
        result = real_copytree(source, destination, *args, **kwargs)
        if Path(source) == backup:  # copytree calls itself for subfolders; act once, at the top
            (Path(destination) / "b.txt").write_text("BETA\n")  # five bytes, as in the backup
        return result

    monkeypatch.setattr(harness.shutil, "copytree", corrupt_copy)
    with pytest.raises(harness.RestoreFailed, match=r"at b\.txt"):
        harness.restore_target(target, backup)
    assert _tree(target) == FILES


def test_a_copy_without_an_empty_folder_of_the_backup_is_not_swapped_in(fake_repo, monkeypatch):
    target, backup = fake_repo / TARGET, fake_repo / "backup"
    harness.shutil.copytree(target, backup)
    (backup / "empty").mkdir()
    real_copytree = harness.shutil.copytree

    def drop_the_folder(source, destination, *args, **kwargs):
        result = real_copytree(source, destination, *args, **kwargs)
        if Path(source) == backup:  # copytree calls itself for subfolders; act once, at the top
            (Path(destination) / "empty").rmdir()
        return result

    monkeypatch.setattr(harness.shutil, "copytree", drop_the_folder)
    with pytest.raises(harness.RestoreFailed, match=r"at empty"):
        harness.restore_target(target, backup)
    assert _tree(target) == FILES


# --- a step, and the record that it is not restored ------------------------------------


def test_a_step_restores_its_target_and_leaves_no_record(fake_repo):
    result = _run(fake_repo, f"printf changed > {TARGET}/b.txt && printf stray > {TARGET}/stray.txt")
    assert result.status in {"VERIFIED", "FAILED"}, result
    assert _tree(fake_repo / TARGET) == FILES
    assert harness.unrestored_steps() == {}


def test_the_record_exists_while_the_command_runs(fake_repo):
    """Written after the backup and before the command, so a kill at any later point leaves it."""
    seen = fake_repo / "seen.txt"
    record = harness.not_restored_record("act:test")
    _run(fake_repo, f"cp {record} {seen}")
    text = seen.read_text()
    assert str(_backup_of(fake_repo).parent.parent) in text and str(fake_repo / TARGET) in text
    assert not record.exists()


def test_backups_are_kept_apart_by_checkout(fake_repo, monkeypatch):
    here = harness.step_backup_dir("act:test")
    monkeypatch.setattr(harness, "REPO_ROOT", fake_repo / "another_checkout")
    assert harness.step_backup_dir("act:test") != here
    assert harness.step_backup_dir("act:test").name == here.name == "act_test"


def _fail_the_restore(monkeypatch):
    def refuse(original, backup):
        raise harness.RestoreFailed(original, backup, "no space left on device")

    monkeypatch.setattr(harness, "restore_target", refuse)


def _isolate(repo: Path, monkeypatch) -> None:
    monkeypatch.setattr(harness, "REPO_ROOT", repo)
    monkeypatch.setattr(harness, "BACKUP_ROOT", repo / "_backups")


def test_a_failed_restore_stops_the_step_and_keeps_the_record(fake_repo, monkeypatch):
    _fail_the_restore(monkeypatch)
    with pytest.raises(harness.RestoreFailed) as raised:
        _run(fake_repo, f"printf changed > {TARGET}/b.txt")
    assert _tree(_backup_of(fake_repo)) == FILES, "the backup still holds the pre-replay files"
    message = str(raised.value)
    assert str(_backup_of(fake_repo)) in message and str(fake_repo / TARGET) in message
    assert list(harness.unrestored_steps()) == ["act:test"]
    assert "no space left on device" in harness.unrestored_steps()["act:test"]


def test_a_step_refuses_to_run_while_it_is_recorded_as_not_restored(fake_repo, monkeypatch):
    """Rerunning would delete the backup, the only intact copy."""
    _fail_the_restore(monkeypatch)
    with pytest.raises(harness.RestoreFailed):
        _run(fake_repo, f"printf changed > {TARGET}/b.txt")
    monkeypatch.undo()
    _isolate(fake_repo, monkeypatch)
    ran = fake_repo / "ran.txt"
    with pytest.raises(harness.StepRefused, match="not restored"):
        _run(fake_repo, f"touch {ran}")
    assert not ran.exists()
    assert _tree(_backup_of(fake_repo)) == FILES
    assert harness.run_step(_step(f"touch {ran}"), _entities(fake_repo), {"expected_outputs": ["ent:a"]},
                            timeout=30, dry_run=True).status == "SKIPPED", "a dry run plans and touches nothing"


def test_an_interrupted_restore_leaves_the_record(fake_repo, monkeypatch):
    """Ctrl-C during the restore is not an OSError; the record must already be there."""
    def interrupted(original, backup):
        raise KeyboardInterrupt

    monkeypatch.setattr(harness, "restore_target", interrupted)
    with pytest.raises(KeyboardInterrupt):
        _run(fake_repo, f"printf changed > {TARGET}/b.txt")
    assert list(harness.unrestored_steps()) == ["act:test"]
    assert _tree(_backup_of(fake_repo)) == FILES


def test_a_step_does_not_run_if_the_record_cannot_be_written(fake_repo, monkeypatch):
    blocked = fake_repo / "data" / "provenance"
    blocked.parent.mkdir(parents=True)
    blocked.write_text("a file where the folder should be\n")
    ran = fake_repo / "ran.txt"
    with pytest.raises(harness.StepRefused, match="record"):
        _run(fake_repo, f"touch {ran}")
    assert not ran.exists() and _tree(fake_repo / TARGET) == FILES


# --- free space ---------------------------------------------------------------------


def test_a_step_refuses_to_start_without_room_for_its_copies(fake_repo, monkeypatch):
    monkeypatch.setattr(harness, "free_bytes", lambda path: 1024)
    ran = fake_repo / "ran.txt"
    with pytest.raises(harness.StepRefused, match="free space"):
        _run(fake_repo, f"touch {ran}")
    assert not ran.exists()
    assert not harness.step_backup_dir("act:test").exists(), "nothing is backed up, so nothing can be half-restored"
    assert _tree(fake_repo / TARGET) == FILES
    assert harness.unrestored_steps() == {}


def test_the_space_a_step_needs_grows_with_its_targets(fake_repo):
    target = fake_repo / TARGET
    small = harness.required_free_bytes([target])
    (target / "big.bin").write_bytes(b"x" * 1_000_000)
    assert harness.required_free_bytes([target]) >= small + 2 * 1_000_000
    assert small >= harness.FREE_SPACE_MARGIN_BYTES


# --- a read-only status ---------------------------------------------------------------


def test_status_lists_each_replays_stamp_and_runs_nothing(capsys):
    manifests = [
        ("round1_manifest.yaml", {"activities": [
            {"activity_id": "act:a", "replay": {"verification_status": "VERIFIED"}},
            {"activity_id": "act:b", "replay": {"verification_status": "NOT_ATTEMPTED"}},
            {"activity_id": "act:boundary"},
        ]}),
        ("round2_manifest.yaml", {"activities": [
            {"activity_id": "act:c", "replay": {"verification_status": "STALE"}},
        ]}),
    ]
    assert harness.print_status(manifests) == 1
    printed = capsys.readouterr().out
    assert "act:b" in printed and "NOT_ATTEMPTED" in printed and "act:c" in printed and "STALE" in printed
    assert "act:boundary" not in printed
    assert "1 VERIFIED" in printed
    verified_only = [("round1_manifest.yaml", {"activities": [
        {"activity_id": "act:a", "replay": {"verification_status": "VERIFIED"}}]})]
    assert harness.print_status(verified_only) == 0


# --- the whole run -------------------------------------------------------------------


def _two_step_manifest(repo: Path) -> Path:
    """Two replayable steps; the second must not start after the first's restore fails."""
    import yaml

    (repo / "outputs" / "e").mkdir(parents=True, exist_ok=True)
    (repo / "outputs" / "e" / "z.txt").write_text("zeta\n")
    manifest = {
        "entities": [
            {"entity_id": "ent:a", "path": f"{TARGET}/a.txt", "generated_by": "act:first",
             "sha256": harness.sha256_file(repo / TARGET / "a.txt")},
            {"entity_id": "ent:z", "path": "outputs/e/z.txt", "generated_by": "act:second",
             "sha256": harness.sha256_file(repo / "outputs" / "e" / "z.txt")},
        ],
        "activities": [
            {"activity_id": "act:first", "determinism": "DETERMINISTIC", "used": [], "generated": ["ent:a"],
             "replay": {"command": f"printf 'alpha\\n' > {TARGET}/a.txt", "environment_ref": "env:1",
                        "comparison_method": "BYTEWISE", "expected_outputs": ["ent:a"]}},
            {"activity_id": "act:second", "determinism": "DETERMINISTIC", "used": ["ent:a"], "generated": ["ent:z"],
             "replay": {"command": "touch second_ran.txt && printf 'zeta\\n' > outputs/e/z.txt",
                        "environment_ref": "env:1", "comparison_method": "BYTEWISE",
                        "expected_outputs": ["ent:z"]}},
        ],
    }
    path = repo / "manifest.yaml"
    path.write_text(yaml.safe_dump(manifest, sort_keys=False))
    return path


def _main(repo: Path, monkeypatch, *extra: str) -> int:
    monkeypatch.setattr(sys, "argv", ["run_provenance_replay.py", "--manifests", str(_two_step_manifest(repo)),
                                      "--output", str(repo / "results.json"), *extra])
    return harness.main()


def _results(repo: Path) -> dict:
    import json

    path = repo / "results.json"
    return json.loads(path.read_text()) if path.exists() else {}


def test_a_run_verifies_both_steps_and_leaves_the_tree_as_it_was(fake_repo, monkeypatch):
    assert _main(fake_repo, monkeypatch) == 0
    assert {key: value["status"] for key, value in _results(fake_repo).items()} == {
        "act:first": "VERIFIED", "act:second": "VERIFIED"}
    assert _tree(fake_repo / TARGET) == FILES
    assert not list((fake_repo / "results.json").parent.glob("results.json.*")), "no temporary receipts file is left"


def test_a_failed_restore_stops_the_run_with_its_own_exit_code(fake_repo, monkeypatch, capsys):
    """Later steps may read the target that was not restored, and the recipe must not rebuild."""
    _fail_the_restore(monkeypatch)
    assert _main(fake_repo, monkeypatch) == harness.RESTORE_FAILED_EXIT
    assert harness.RESTORE_FAILED_EXIT not in (0, 1)
    assert not (fake_repo / "second_ran.txt").exists()
    results = _results(fake_repo)
    assert set(results) == {"act:first"} and results["act:first"]["status"] == "ERROR"
    printed = capsys.readouterr().out
    assert "RESTORE FAILED" in printed and str(_backup_of(fake_repo, "act:first")) in printed


def test_the_exit_code_survives_a_receipts_file_that_cannot_be_written(fake_repo, monkeypatch, capsys):
    """On a full disk the receipts write fails too; the banner and the exit code must not depend on it."""
    _fail_the_restore(monkeypatch)
    (fake_repo / "results.json").mkdir()  # a folder where the file should be: the write raises
    assert _main(fake_repo, monkeypatch) == harness.RESTORE_FAILED_EXIT
    assert "RESTORE FAILED" in capsys.readouterr().out


def test_no_replay_starts_while_a_step_is_recorded_as_not_restored(fake_repo, monkeypatch, capsys):
    """A retry must not run later steps on the unrestored target, and the recipe must not rebuild."""
    _fail_the_restore(monkeypatch)
    assert _main(fake_repo, monkeypatch) == harness.RESTORE_FAILED_EXIT
    monkeypatch.undo()
    _isolate(fake_repo, monkeypatch)
    before = _results(fake_repo)
    capsys.readouterr()
    assert _main(fake_repo, monkeypatch, "--only", "act:second") == harness.RESTORE_FAILED_EXIT
    assert not (fake_repo / "second_ran.txt").exists()
    assert _results(fake_repo) == before
    printed = capsys.readouterr().out
    assert "act:first" in printed and str(_backup_of(fake_repo, "act:first").parent.parent) in printed
    assert _tree(_backup_of(fake_repo, "act:first")) == FILES


def test_a_step_refused_for_space_is_not_recorded_and_stops_the_run(fake_repo, monkeypatch, capsys):
    """A low disk must not replace VERIFIED receipts with errors when nothing ran."""
    assert _main(fake_repo, monkeypatch) == 0
    verified = _results(fake_repo)
    (fake_repo / "second_ran.txt").unlink()
    monkeypatch.setattr(harness, "free_bytes", lambda path: 1024)
    assert _main(fake_repo, monkeypatch) == harness.REFUSED_EXIT
    assert harness.REFUSED_EXIT not in (0, 1, harness.RESTORE_FAILED_EXIT)
    assert _results(fake_repo) == verified
    assert not (fake_repo / "second_ran.txt").exists(), "the run stops at the first refusal"
    assert "free space" in capsys.readouterr().out


def test_the_recipe_does_not_rebuild_after_a_failed_restore():
    """`just verify-provenance-replay` builds after the replay; not when the tree is unrestored."""
    recipe = (REPO_ROOT / "justfile").read_text().split("verify-provenance-replay *ARGS", 1)[1].split("\n\n", 1)[0]
    assert str(harness.RESTORE_FAILED_EXIT) in recipe and "build_provenance_manifest.py" in recipe
    assert recipe.index(f'"$rc" -eq {harness.RESTORE_FAILED_EXIT}') < recipe.index("build_provenance_manifest.py")


# --- from the second review (#2265) -----------------------------------------------------


def test_restore_recreates_a_parent_folder_the_command_removed(fake_repo):
    target, backup = fake_repo / TARGET, fake_repo / "backup"
    harness.shutil.copytree(target, backup)
    harness.shutil.rmtree(target.parent)
    harness.restore_target(target, backup)
    assert _tree(target) == FILES


def test_free_space_is_checked_where_a_linked_target_really_lives(fake_repo, monkeypatch):
    """The restore's staging copy is made beside the real folder, which may be another volume."""
    real = fake_repo / "other_volume" / "d"
    real.parent.mkdir()
    (fake_repo / TARGET).rename(real)
    (fake_repo / TARGET).symlink_to(real, target_is_directory=True)
    full = real.parent.resolve()
    monkeypatch.setattr(harness, "free_bytes", lambda path: 1024 if Path(path).resolve() == full else 10**12)
    ran = fake_repo / "ran.txt"
    with pytest.raises(harness.StepRefused, match="free space"):
        _run(fake_repo, f"touch {ran}")
    assert not ran.exists()


def test_a_failed_restores_receipt_keeps_the_steps_bindings(fake_repo, monkeypatch):
    """Every receipt carries its bound-source digest and declaration, a failed restore's too."""
    import yaml

    (fake_repo / "bound.txt").write_text("bound\n")
    manifest_path = _two_step_manifest(fake_repo)
    manifest = yaml.safe_load(manifest_path.read_text())
    manifest["activities"][0]["replay"]["bound_source_files"] = ["bound.txt"]
    manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False))
    _fail_the_restore(monkeypatch)
    monkeypatch.setattr(sys, "argv", ["run_provenance_replay.py", "--manifests", str(manifest_path),
                                      "--output", str(fake_repo / "results.json")])
    assert harness.main() == harness.RESTORE_FAILED_EXIT
    receipt = _results(fake_repo)["act:first"]
    assert receipt["status"] == "ERROR" and "restore failed" in receipt["message"]
    assert receipt["bound_source_files"] == ["bound.txt"] and receipt["bound_sources_sha256"]
    assert receipt["exit_code"] == 0, "the command itself ran and exited 0"


def test_the_builder_refuses_while_a_step_is_not_restored(tmp_path, monkeypatch, capsys):
    """A killed runner returns no exit code of its own; the builder must not record the changed files."""
    from microgrowagents.provenance import replay_code
    from microgrowagents.provenance.builder import orchestrator

    record = tmp_path / replay_code.NOT_RESTORED_DIR / "act_x.txt"
    record.parent.mkdir(parents=True)
    record.write_text("activity: act:x\nbackup: somewhere\n")
    monkeypatch.setattr(orchestrator, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(orchestrator, "build_all", lambda: pytest.fail("the builder must refuse before it builds"))
    monkeypatch.setattr(sys, "argv", ["build_provenance_manifest.py", "--output-dir", str(tmp_path / "out")])
    assert orchestrator.main() == 3
    assert not (tmp_path / "out").exists()
    assert "act:x" in capsys.readouterr().err
    record.unlink()
    assert replay_code.unrestored_replay_records(tmp_path) == {}


def test_the_recipe_checks_for_a_record_before_it_builds():
    recipe = (REPO_ROOT / "justfile").read_text().split("verify-provenance-replay *ARGS", 1)[1].split("\n\n", 1)[0]
    assert recipe.index("replay_not_restored") < recipe.index("build_provenance_manifest.py")


# --- from the third review (#2266) ------------------------------------------------------


def test_the_recipe_does_not_rebuild_after_a_refusal():
    """Nothing ran, so there is nothing to stamp, and a low disk is no place to rewrite manifests."""
    recipe = (REPO_ROOT / "justfile").read_text().split("verify-provenance-replay *ARGS", 1)[1].split("\n\n", 1)[0]
    assert recipe.index(f'"$rc" -eq {harness.REFUSED_EXIT}') < recipe.index("build_provenance_manifest.py")


def test_a_record_that_cannot_be_written_leaves_no_partial_record(fake_repo):
    folder = fake_repo / harness.NOT_RESTORED_DIR
    folder.mkdir(parents=True)
    folder.chmod(0o555)
    ran = fake_repo / "ran.txt"
    try:
        if os.access(folder, os.W_OK):
            pytest.skip("this user can write a read-only folder")
        with pytest.raises(harness.StepRefused, match="record"):
            _run(fake_repo, f"touch {ran}")
    finally:
        folder.chmod(0o755)
    assert not ran.exists()
    assert list(folder.iterdir()) == [], "no record and no temporary file may be left"
    assert harness.unrestored_steps() == {}


def test_a_step_whose_target_holds_the_record_folder_cannot_run(fake_repo):
    """Restoring that target would delete the record that protects the backup.

    It is that step's own error, not a reason to stop the run: nothing that refuses it
    would refuse the next step (#2267).
    """
    inside = fake_repo / "data" / "provenance" / "x.txt"
    inside.parent.mkdir(parents=True)
    inside.write_text("x\n")
    entities = {"ent:x": {"path": "data/provenance/x.txt", "sha256": harness.sha256_file(inside)}}
    ran = fake_repo / "ran.txt"
    result = harness.run_step(_step(f"touch {ran}"), entities, {"expected_outputs": ["ent:x"]},
                              timeout=30, dry_run=False)
    assert result.status == "ERROR" and "record" in result.message
    assert not ran.exists() and harness.unrestored_steps() == {}


def test_an_error_before_the_command_leaves_no_record(fake_repo, monkeypatch):
    """The command never ran, so the checkout must not be locked."""
    def no_process(*args, **kwargs):
        raise OSError("cannot start a process")

    monkeypatch.setattr(harness.subprocess, "run", no_process)
    result = _run(fake_repo, "true")
    assert result.status == "ERROR" and "cannot start a process" in result.message
    assert harness.unrestored_steps() == {} and _tree(fake_repo / TARGET) == FILES


def test_a_failed_restore_rewrites_a_record_that_went_missing(fake_repo, monkeypatch):
    """Whatever removed the record during the step, a failed restore must leave one."""
    def remove_the_record_then_fail(original, backup):
        harness.shutil.rmtree(fake_repo / harness.NOT_RESTORED_DIR)
        raise harness.RestoreFailed(original, backup, "no space left on device")

    monkeypatch.setattr(harness, "restore_target", remove_the_record_then_fail)
    with pytest.raises(harness.RestoreFailed):
        _run(fake_repo, f"printf changed > {TARGET}/b.txt")
    record = harness.unrestored_steps()["act:test"]
    assert str(harness.step_backup_dir("act:test")) in record and "RESTORE FAILED" in record


# --- from the fourth review (#2267) -----------------------------------------------------


def _record_for(repo: Path, pid: int) -> None:
    import socket

    record = repo / harness.NOT_RESTORED_DIR / "act_other.txt"
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(f"activity: act:other\nbackup: somewhere\npid: {pid}\nhost: {socket.gethostname()}\n")


def test_the_record_names_the_process_that_wrote_it(fake_repo):
    import socket

    seen = fake_repo / "seen.txt"
    _run(fake_repo, f"cp {harness.not_restored_record('act:test')} {seen}")
    text = seen.read_text()
    assert f"pid: {os.getpid()}\n" in text and f"host: {socket.gethostname()}\n" in text


def test_a_running_replay_is_told_apart_from_one_that_died(fake_repo, monkeypatch, capsys):
    import subprocess

    finished = subprocess.Popen([sys.executable, "-c", "pass"])
    finished.wait()
    _record_for(fake_repo, os.getpid())
    assert _main(fake_repo, monkeypatch) == harness.RESTORE_FAILED_EXIT
    running = capsys.readouterr().out
    assert "is running" in running and "by hand" not in running
    _record_for(fake_repo, finished.pid)
    assert _main(fake_repo, monkeypatch) == harness.RESTORE_FAILED_EXIT
    died = capsys.readouterr().out
    assert "by hand" in died and "is running" not in died


def test_a_refused_run_keeps_its_exit_code_when_the_receipts_cannot_be_written(fake_repo, monkeypatch):
    """Exit 1 would send the recipe on to rebuild on the nearly full disk."""
    monkeypatch.setattr(harness, "free_bytes", lambda path: 1024)
    (fake_repo / "results.json").mkdir()
    assert _main(fake_repo, monkeypatch) == harness.REFUSED_EXIT


def test_the_recipes_message_after_a_refusal_does_not_say_nothing_ran():
    recipe = (REPO_ROOT / "justfile").read_text().split("verify-provenance-replay *ARGS", 1)[1].split("\n\n", 1)[0]
    assert "nothing ran" not in recipe and "build-provenance-manifest" in recipe
