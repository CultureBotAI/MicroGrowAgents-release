"""The read-only checks run before a deposit stage is removed must not pass when the search was incomplete."""
from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path

import pytest

from scripts.adhoc import check_gate_inventory_against_candidate_20261210 as inventory
from scripts.adhoc import compare_deposit_staging_folders_20261209 as compare
from scripts.adhoc import measure_shared_blocks_of_stage_files_20261209 as measure
from scripts.adhoc import preflight_stage_removal_20261209 as preflight
from scripts.adhoc import recheck_survivors_of_removed_stages_20261210 as recheck


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _rows(table: Path) -> list[dict[str, str]]:
    with table.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def _compare(tmp_path: Path, old: list[Path], kept: list[Path], out: Path | None = None) -> Path:
    out = out or tmp_path / "out.tsv"
    arguments = [part for root in old for part in ("--old", str(root))] + [part for root in kept for part in ("--kept", str(root))]
    compare.main([*arguments, "--checkout", str(tmp_path / "checkout"), "--out", str(out)])
    return out


def test_compare_says_which_old_files_have_a_copy_in_a_kept_folder_or_in_the_checkout(tmp_path: Path) -> None:
    _write(tmp_path / "old/stage/repository_files/a.txt", "in kept")
    _write(tmp_path / "old/stage/repository_files/b.txt", "in checkout")
    _write(tmp_path / "old/stage/.binding.json", "only here")
    _write(tmp_path / "kept/stage/elsewhere/renamed.txt", "in kept")
    _write(tmp_path / "checkout/b.txt", "in checkout")

    rows = {row["path"]: row for row in _rows(_compare(tmp_path, [tmp_path / "old/stage"], [tmp_path / "kept"]))}

    assert (rows["repository_files/a.txt"]["in_kept"], rows["repository_files/a.txt"]["same_bytes_in_checkout"]) == ("True", "False")
    assert (rows["repository_files/b.txt"]["in_kept"], rows["repository_files/b.txt"]["same_bytes_in_checkout"]) == ("False", "True")
    assert (rows[".binding.json"]["in_kept"], rows[".binding.json"]["same_bytes_in_checkout"]) == ("False", "False")


def test_compare_refuses_a_kept_folder_that_contains_the_old_one(tmp_path: Path) -> None:
    """Otherwise every old file is its own "copy in a kept folder"."""
    _write(tmp_path / "run/stage/a.txt", "the only copy")
    (tmp_path / "checkout").mkdir()

    with pytest.raises(SystemExit, match="contains"):
        _compare(tmp_path, [tmp_path / "run/stage"], [tmp_path / "run"])
    assert not (tmp_path / "out.tsv").exists()


def test_compare_refuses_the_same_old_folder_under_two_names(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Otherwise each of its files is "also in another old folder"."""
    _write(tmp_path / "run/stage/a.txt", "the only copy")
    _write(tmp_path / "kept/b.txt", "something else")
    (tmp_path / "checkout").mkdir()
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit, match="same folder"):
        _compare(tmp_path, [tmp_path / "run/stage", Path("run/stage")], [tmp_path / "kept"])


def test_compare_stops_on_a_folder_that_does_not_exist(tmp_path: Path) -> None:
    _write(tmp_path / "old/a.txt", "the only copy")
    (tmp_path / "checkout").mkdir()

    with pytest.raises(SystemExit, match="not a directory"):
        _compare(tmp_path, [tmp_path / "old"], [tmp_path / "kpet"])


def test_compare_does_not_write_through_a_dangling_link_at_the_output_path(tmp_path: Path) -> None:
    _write(tmp_path / "old/a.txt", "x")
    _write(tmp_path / "kept/a.txt", "x")
    (tmp_path / "checkout").mkdir()
    out = tmp_path / "out.tsv"
    out.symlink_to(tmp_path / "elsewhere.tsv")

    with pytest.raises(SystemExit, match="exists"):
        _compare(tmp_path, [tmp_path / "old"], [tmp_path / "kept"], out)
    assert not (tmp_path / "elsewhere.tsv").exists()


def _preflight(capsys: pytest.CaptureFixture[str], roots: list[Path], target: Path) -> dict:
    preflight.main([*[part for root in roots for part in ("--search-root", str(root))], str(target)])
    return json.loads(capsys.readouterr().out)


def test_preflight_reports_a_link_from_outside_that_resolves_into_the_target(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write(tmp_path / "stage/data/a.txt", "x")
    (tmp_path / "other").mkdir()
    (tmp_path / "other/ref").symlink_to(tmp_path / "stage/data/a.txt")

    report = _preflight(capsys, [tmp_path], tmp_path / "stage")

    assert report["targets"][str(tmp_path / "stage")]["inbound_symbolic_links"] == [str(tmp_path / "other/ref")]


def test_preflight_counts_a_link_to_a_directory_inside_the_target(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write(tmp_path / "stage/a.txt", "x")
    _write(tmp_path / "elsewhere/b.txt", "y")
    (tmp_path / "stage/linked").symlink_to(tmp_path / "elsewhere", target_is_directory=True)

    report = _preflight(capsys, [tmp_path], tmp_path / "stage")

    assert report["targets"][str(tmp_path / "stage")]["symbolic_links_inside"] == 1


def test_preflight_stops_on_a_search_root_that_does_not_exist(tmp_path: Path) -> None:
    """A misspelt root would otherwise be scanned as empty and report no inbound link."""
    _write(tmp_path / "stage/a.txt", "x")

    with pytest.raises(SystemExit, match="not a directory"):
        preflight.main(["--search-root", str(tmp_path / "handofs"), str(tmp_path / "stage")])


def test_measure_refuses_a_staying_folder_that_contains_the_target(tmp_path: Path) -> None:
    """Otherwise every file of the target shares blocks with "a folder that stays": itself."""
    _write(tmp_path / "run/stage/a.txt", "x")

    with pytest.raises(SystemExit, match="contains"):
        measure.main(["--target", str(tmp_path / "run/stage"), "--stays", str(tmp_path / "run"),
                      "--checkout", str(tmp_path), "--scratch", str(tmp_path)])


def test_measure_counts_a_file_it_could_not_map_apart_from_a_file_on_blocks_of_its_own() -> None:
    staying = {(1000, 2000)}
    counts = measure.tally([(10, (1000, 2000), None), (20, (5, 6), None), (40, None, None), (80, (7, 8), (7, 8))], staying, set())

    assert counts == {"bytes_shared_with_a_folder_that_stays": 10, "bytes_shared_with_the_checkout_file": 80,
                      "bytes_shared_only_with_another_target": 0, "bytes_on_blocks_of_its_own": 20, "bytes_not_mapped": 40}


@pytest.mark.skipif(sys.platform != "darwin", reason="reads device offsets with a macOS fcntl command and clones with cp -c")
def test_measure_self_check_leaves_an_existing_scratch_file_alone(tmp_path: Path) -> None:
    mine = _write(tmp_path / "shared-blocks-self-check-source.bin", "a file someone else put here")

    measure.self_check(tmp_path)

    assert mine.read_text(encoding="utf-8") == "a file someone else put here"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["shared-blocks-self-check-source.bin"]


def _gate(tmp_path: Path, rows: list[tuple[str, Path]]) -> Path:
    table = tmp_path / "gate.tsv"
    with table.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["folder", "path", "bytes", "sha256", "in_kept", "in_another_old", "same_bytes_in_checkout"])
        for name, source in rows:
            writer.writerow(["stage", name, source.stat().st_size, compare.sha256(source), True, False, False])
    return table


def _recheck(tmp_path: Path, gate: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, dict]:
    status = recheck.main(["--gate", str(gate), "--removed", str(tmp_path / "gone/stage"), "--kept", str(tmp_path / "kept"),
                           "--checkout", str(tmp_path / "checkout"), "--search-root", str(tmp_path), "--out", str(tmp_path / "recheck.tsv")])
    return status, json.loads(capsys.readouterr().out)


def test_recheck_finds_each_removed_file_in_a_kept_folder_or_in_the_checkout(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    a, b = _write(tmp_path / "kept/x/renamed.txt", "first"), _write(tmp_path / "checkout/data/b.txt", "second")
    gate = _gate(tmp_path, [("repository_files/data/a.txt", a), ("repository_files/data/b.txt", b)])

    status, report = _recheck(tmp_path, gate, capsys)

    assert status == 0 and report["without_a_surviving_copy"] == 0
    assert report["by_kind_of_surviving_copy"] == {"file in a kept folder": 1, "checkout file at the same path": 1}


def test_recheck_fails_when_the_only_copy_has_other_bytes_now(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    a = _write(tmp_path / "kept/a.txt", "first")
    gate = _gate(tmp_path, [("repository_files/a.txt", a)])
    a.write_text("FIRST", encoding="utf-8")
    (tmp_path / "checkout").mkdir()

    status, report = _recheck(tmp_path, gate, capsys)

    assert status == 1 and report["without_a_surviving_copy"] == 1


def test_recheck_fails_on_a_link_that_passes_through_a_removed_folder(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Also when the link's own target still exists: kept/ref -> gone/stage/relay -> archive would break with the stage."""
    a = _write(tmp_path / "kept/a.txt", "first")
    gate = _gate(tmp_path, [("repository_files/a.txt", a)])
    (tmp_path / "checkout").mkdir()
    (tmp_path / "gone").mkdir()
    os.symlink(tmp_path / "gone/stage/relay", tmp_path / "kept/ref")

    status, report = _recheck(tmp_path, gate, capsys)

    assert status == 1 and report["links_that_pass_through_a_removed_folder"] == [str(tmp_path / "kept/ref")]


def _candidate(tmp_path: Path, items: list[tuple[str, Path]]) -> Path:
    record = tmp_path / "candidate.json"
    record.write_text(json.dumps({"candidate_id": "example", "payload_items": [
        {"deposit_path": name, "sha256": compare.sha256(source), "size_bytes": source.stat().st_size} for name, source in items]}), encoding="utf-8")
    return record


def _binding(tmp_path: Path, record: Path) -> Path:
    return _write(tmp_path / "kept/.deposit-binding.json", json.dumps({"binding": {"candidate_id": "example", "candidate_sha256": compare.sha256(record)}}))


def test_inventory_matches_when_the_gate_lists_every_payload_entry_and_the_binding_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    a, b = _write(tmp_path / "src/a.txt", "first"), _write(tmp_path / "src/b.txt", "second")
    record = _candidate(tmp_path, [("repository_files/a.txt", a), ("repository_files/b.txt", b)])
    binding = _binding(tmp_path, record)
    gate = _gate(tmp_path, [("repository_files/a.txt", a), ("repository_files/b.txt", b), (".deposit-binding.json", binding)])

    status = inventory.main(["--gate", str(gate), "--candidate", str(record), "--binding", str(binding)])

    report = json.loads(capsys.readouterr().out)
    assert status == 0 and report["payload_entries"] == 2 and report["gate_rows"] == 3
    assert report["payload_entries_missing_from_the_gate"] == [] and report["gate_rows_outside_the_candidate"] == [".deposit-binding.json"]


def test_inventory_fails_when_the_gate_missed_a_payload_entry(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A folder the gate could not read would leave its files out of the gate table, and out of every later check."""
    a, b = _write(tmp_path / "src/a.txt", "first"), _write(tmp_path / "src/b.txt", "second")
    record = _candidate(tmp_path, [("repository_files/a.txt", a), ("repository_files/b.txt", b)])
    binding = _binding(tmp_path, record)
    gate = _gate(tmp_path, [("repository_files/a.txt", a), (".deposit-binding.json", binding)])

    status = inventory.main(["--gate", str(gate), "--candidate", str(record), "--binding", str(binding)])

    assert status == 1 and json.loads(capsys.readouterr().out)["payload_entries_missing_from_the_gate"] == ["repository_files/b.txt"]


def test_inventory_fails_when_the_binding_names_another_candidate_record(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    a = _write(tmp_path / "src/a.txt", "first")
    record = _candidate(tmp_path, [("repository_files/a.txt", a)])
    binding = _binding(tmp_path, record)
    gate = _gate(tmp_path, [("repository_files/a.txt", a), (".deposit-binding.json", binding)])
    record.write_text(record.read_text(encoding="utf-8") + "\n", encoding="utf-8")

    status = inventory.main(["--gate", str(gate), "--candidate", str(record), "--binding", str(binding)])

    assert status == 1 and json.loads(capsys.readouterr().out)["binding_names_this_candidate_record"] is False
