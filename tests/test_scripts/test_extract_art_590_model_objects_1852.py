"""#1852: the deposit carries the 590 nm run's three saved ART model objects, as bytes only.

The owner decided on 2026-11-30 that the next dated candidate carries them, and the same day
(US Pacific) that they go under CC BY 4.0 by the owner's decision, with the checkpoints folder
left out; on 2026-12-01, that the 2026-12-01 candidate carries them (#1862, finding 4e). The
producer reads the three archive members as bytes (it never unpickles them), checks each size
against #1852 and each hash against the earlier copy of the archive, and records neither
archive's identity (#1677).
"""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

import pytest

from scripts.adhoc import extract_art_590_model_objects_1852 as extract

PREFIX = "ART_590nm/results/dbtl3_590/art_output/"
OBJECTS = {
    "art.cpkl": b"A" * 7,
    "art_exploitation.cpkl": b"B" * 5,
    "art_exploration.cpkl": b"C" * 6,
}


def _archive(path: Path, objects: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("ART_590nm/README.txt", b"other member")
        for name, data in objects.items():
            archive.writestr(PREFIX + name, data)


def _earlier(path: Path, objects: dict[str, bytes]) -> Path:
    folder = path / "earlier" / PREFIX
    folder.mkdir(parents=True)
    for name, data in objects.items():
        (folder / name).write_bytes(data)
    return path / "earlier"


def _run(
    tmp_path: Path,
    objects: dict[str, bytes],
    sizes: dict[str, int] | None = None,
    earlier: dict[str, bytes] | None = None,
) -> int:
    archive = tmp_path / "delivery.zip"
    _archive(archive, objects)
    root = tmp_path / "root"
    root.mkdir(exist_ok=True)
    sizes = sizes or {name: len(data) for name, data in OBJECTS.items()}
    return extract.main(
        [
            "--archive",
            str(archive),
            "--earlier-copy",
            str(_earlier(tmp_path, earlier or objects)),
            "--root",
            str(root),
            "--output-dir",
            "data/art_590_run/art_output",
            "--record",
            "record.json",
            *[f"--expect-size={name}={size}" for name, size in sizes.items()],
        ]
    )


def test_it_copies_the_three_objects_byte_for_byte(tmp_path: Path) -> None:
    assert _run(tmp_path, OBJECTS) == 0
    out = tmp_path / "root" / "data/art_590_run/art_output"
    assert sorted(p.name for p in out.iterdir()) == sorted(OBJECTS)
    for name, data in OBJECTS.items():
        assert (out / name).read_bytes() == data
    record = json.loads((tmp_path / "root" / "record.json").read_text())
    assert [m["archive_member"] for m in record["members"]] == [PREFIX + n for n in sorted(OBJECTS)]
    for member in record["members"]:
        data = OBJECTS[Path(member["archive_member"]).name]
        assert (
            member["path"] == "data/art_590_run/art_output/" + Path(member["archive_member"]).name
        )
        assert (member["sha256"], member["size_bytes"]) == (
            hashlib.sha256(data).hexdigest(),
            len(data),
        )
        assert member["same_bytes_as_the_earlier_copy"] is True
    text = json.dumps(record)
    assert "delivery.zip" not in text and str(tmp_path) not in text, "no archive identity (#1677)"
    assert hashlib.sha256((tmp_path / "delivery.zip").read_bytes()).hexdigest() not in text


@pytest.mark.parametrize(
    ("objects", "sizes", "earlier", "why"),
    [
        ({k: v for k, v in OBJECTS.items() if k != "art.cpkl"}, None, None, "a member is missing"),
        (
            OBJECTS,
            {**{n: len(d) for n, d in OBJECTS.items()}, "art.cpkl": 99},
            None,
            "size differs",
        ),
        (OBJECTS, None, {**OBJECTS, "art.cpkl": b"Z" * 7}, "differs from the earlier copy"),
    ],
)
def test_it_refuses_and_writes_nothing(
    tmp_path: Path,
    objects: dict[str, bytes],
    sizes: dict[str, int] | None,
    earlier: dict[str, bytes] | None,
    why: str,
) -> None:
    assert _run(tmp_path, objects, sizes, earlier) == 1, why
    assert (
        not (tmp_path / "root" / "data").exists()
        and not (tmp_path / "root" / "record.json").exists()
    )


def test_it_never_overwrites(tmp_path: Path) -> None:
    assert _run(tmp_path, OBJECTS) == 0
    (tmp_path / "earlier").rename(tmp_path / "earlier-1")
    assert _run(tmp_path, OBJECTS) == 1


REPO = Path(__file__).resolve().parents[2]
SIZES_1852 = {
    "art.cpkl": 18_715_071,
    "art_exploitation.cpkl": 18_688_003,
    "art_exploration.cpkl": 18_693_044,
}


def test_the_tracked_record_gives_the_sizes_1852_gives_and_no_archive_identity() -> None:
    path = REPO / "provenance/deposit/art_590_model_objects_2026-12-01.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["generator"] == extract.GENERATOR and record["issue"] == "#1852"
    sizes = {Path(m["path"]).name: m["size_bytes"] for m in record["members"]}
    assert sizes == SIZES_1852
    for member in record["members"]:
        name = Path(member["path"]).name
        assert member["archive_member"] == extract.MEMBER_PREFIX + name
        assert member["path"] == f"data/art_590_run/art_output/{name}"
        assert member["same_bytes_as_the_earlier_copy"] is True
    text = path.read_text(encoding="utf-8")
    assert ".zip" not in text and "/Users/" not in text, "no archive identity (#1677)"
    assert "never loads" in record["safety"]
    # The CC BY 4.0 decision is of 2026-11-30, as the operator-terms record dates it (#1862).
    (terms,) = [d for d in record["decisions"] if "CC BY 4.0" in d]
    assert terms.startswith("2026-11-30")
