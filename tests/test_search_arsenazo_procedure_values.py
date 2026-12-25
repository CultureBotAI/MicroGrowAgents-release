"""The search behind a statement that no record holds the assay procedure's values (#2030, #2053).

The statement is one of absence, so the search must find other spellings of a value, must not
count a different number that contains the same digits, and must fail when it cannot read.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.adhoc import search_arsenazo_procedure_values_20261208 as search


def tree(root: Path) -> None:
    (root / "docs").mkdir()
    (root / "tmp").mkdir()
    (root / ".venv").mkdir()
    (root / "outputs").mkdir()
    (root / "docs" / "a.md").write_text("Arsenazo III: add HCl (0.5 M), spin at 4000 g, read after 120 min.\n", encoding="utf-8")
    (root / "docs" / "b.md").write_text("arsenazo assay with 12 µL acid and 4,000 rcf; then 5 M HCl; 20 minutes.\n", encoding="utf-8")
    (root / "docs" / "c.md").write_text("No assay here, only 0.5 M HCl.\n", encoding="utf-8")
    (root / "outputs" / "ignored.txt").write_text("ARSENAZO at 200 rpm with 2.5 uL and 112 µL\n", encoding="utf-8")
    (root / "tmp" / "scratch.md").write_text("arsenazo 0.5 M HCl\n", encoding="utf-8")
    (root / ".venv" / "x.py").write_text("arsenazo 0.5 M HCl\n", encoding="utf-8")
    (root / "docs" / "paper.pdf").write_text("arsenazo 0.5 M HCl\n", encoding="utf-8")
    (root / "docs" / "blob.bin").write_bytes(b"arsenazo\x00 0.5 M HCl")


def test_the_list_holds_every_text_file_that_names_the_assay_whatever_git_ignores(tmp_path: Path) -> None:
    tree(tmp_path)
    (tmp_path / ".gitignore").write_text("outputs/\n", encoding="utf-8")
    assert [path.relative_to(tmp_path).as_posix() for path in search.files_naming_the_assay(tmp_path)] == [
        "docs/a.md", "docs/b.md", "outputs/ignored.txt"]


def test_other_spellings_are_found_and_other_numbers_are_not(tmp_path: Path) -> None:
    tree(tmp_path)
    counts = search.count_values(search.files_naming_the_assay(tmp_path))
    assert counts["0.5 M HCl"] == 1          # "HCl (0.5 M)"
    assert counts["5 M HCl"] == 1            # b.md only: "0.5 M HCl" is not 5 M
    assert counts["4,000 x g"] == 2          # "4000 g" and "4,000 rcf"
    assert counts["12 µL"] == 1              # with a no-break space; "112 µL" is another number
    assert counts["20 min"] == 1             # "20 minutes"; "120 min" is another number
    assert counts["200 rpm"] == 1
    assert counts["2.5 µL"] == 1
    assert set(counts) == set(search.VALUES)


def test_a_file_that_cannot_be_read_stops_the_search(tmp_path: Path) -> None:
    tree(tmp_path)
    locked = tmp_path / "docs" / "locked.md"
    locked.write_text("arsenazo\n", encoding="utf-8")
    locked.chmod(0)
    try:
        if locked.stat().st_uid == 0 or _readable(locked):
            pytest.skip("this user can read a file without read permission")
        with pytest.raises(SystemExit, match="could not be read"):
            search.files_naming_the_assay(tmp_path)
    finally:
        locked.chmod(0o644)


def _readable(path: Path) -> bool:
    try:
        path.read_bytes()
    except OSError:
        return False
    return True


def test_a_root_that_is_not_a_directory_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="is not a directory"):
        search.files_naming_the_assay(tmp_path / "absent")


def test_the_list_is_written_where_the_caller_asked_not_inside_the_searched_tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    searched = tmp_path / "checkout"
    searched.mkdir()
    tree(searched)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    assert search.main(["--root", str(searched), "--list-out", "list.txt"]) == 0
    assert (elsewhere / "list.txt").read_text(encoding="utf-8").splitlines() == ["docs/a.md", "docs/b.md", "outputs/ignored.txt"]
    assert not (searched / "list.txt").exists()
