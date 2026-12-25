"""The reviewed lists of the 2026-12-24 stage follow from the 2026-12-23 ones and the scans (#2338).

Each tracked list holds everything its scan found, so it stands in for the scan's report here.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from scripts.adhoc import write_stage_reviewed_lists_20261224 as writer
from tests.release_tree import unless_shipped

REPO_ROOT = Path(__file__).resolve().parents[2]
# The public tree carries neither of the earlier lists.
pytestmark = unless_shipped(*(path.format(writer.EARLIER) for path in writer.LISTS.values()))

ARCHIVE = writer.REPORTS_ARCHIVE
LABEL = writer.NEW_FIGURE[0]


def _read(name: str, date: str) -> str:
    return (REPO_ROOT / writer.LISTS[name].format(date)).read_text(encoding="utf-8")


def _report_740() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(_read("740", writer.NOW))
    return loaded


def _private_report() -> dict[str, Any]:
    tracked = json.loads(_read("private", writer.NOW))
    return {
        **tracked,
        "bound_to_candidate": True,
        "errors": {},
        "every_member_read_whole": True,
        "members": tracked["members_scanned"],
    }


def _plot_text(**changes: Any) -> dict[str, Any]:
    """The report of a scan of the two plots' text that read every file and found nothing."""
    return {"files_read": writer.PLOT_TEXT_FILES, **{kind: {} for kind in writer.KINDS}, **changes}


def test_the_lists_regenerate_from_the_scans() -> None:
    report = _report_740()
    assert writer.list_740(report, _plot_text(), _read("740", writer.EARLIER)) == report
    assert writer.list_private(_private_report(), _read("private", writer.EARLIER)) == json.loads(
        _read("private", writer.NOW)
    )


def test_the_lists_name_this_candidate_and_the_copies_it_carries() -> None:
    for name in writer.LISTS:
        text = _read(name, writer.NOW)
        assert "2026-12-24 deposit candidate" in text and "deposit_views/2026-12-24" in text
        for stale in (
            "2026-12-23 deposit candidate",
            "mint_deposit_candidate_20261223",
            "deposit_views/2026-12-21",
            "manifest_views_2026-12-22",
        ):
            assert stale not in text, (name, stale)
    assert "manifest_views_2026-12-24.json" in _read("740", writer.NOW)
    assert json.loads(_read("private", writer.NOW))["members_scanned"] == 97


def test_only_the_new_archive_differs_from_the_earlier_lists() -> None:
    """The members carried from the 2026-12-23 candidate have the matches they had, under their new names."""
    before, now = writer.earlier(_read("740", writer.EARLIER)), _report_740()
    assert now["figures"][LABEL].pop(ARCHIVE) == writer.NEW_FIGURE[1]
    assert now["notes"].pop(ARCHIVE) == writer.NEW_NOTE
    assert before == now
    assert not any(ARCHIVE in files for kind in writer.KINDS for files in now[kind].values())

    before, now = writer.earlier(_read("private", writer.EARLIER)), json.loads(_read("private", writer.NOW))
    added = now["not_counted"].pop(ARCHIVE)
    assert {part: list(kinds) for part, kinds in added.items()} == dict.fromkeys(writer.NEW_NOT_COUNTED, ["placeholder"])
    assert all(kinds["placeholder"]["count"] == 1 for kinds in added.values())
    assert ARCHIVE not in now["hits"]
    for key in set(before) | set(now):
        if key not in ("candidate_id", "members_scanned"):
            assert before[key] == now[key], key


def test_every_match_of_the_740_nm_scan_has_a_reason() -> None:
    notes = _report_740()["notes"]
    assert len(notes) == 12 and all(len(reason) > 20 for reason in notes.values())
    reason = notes[ARCHIVE]
    # The same value ships in the code release, where the reviewed list of the public tree has it.
    assert reason.startswith("Unrelated:") and "summary.json" in reason
    assert "provenance/prereg/response_surface_reference_v1.json" in reason
    public = json.loads((REPO_ROOT / "provenance/deposit/art_740_public_mentions_1805.json").read_text("utf-8"))
    assert public["figures"][LABEL]["provenance/prereg/response_surface_reference_v1.json"] == 1


def test_the_740_list_says_how_the_reports_archive_was_searched() -> None:
    criterion = _report_740()["criterion"]
    text = criterion["not_read"]
    assert "the archive of the evaluation reports are stored uncompressed" in text
    assert "two PDF files" in text and "two PNG files" in text and text.count("on 2026-12-24") == 2
    # The surveys archive is carried unchanged, so the search of its Word files' parts stands.
    assert "34 parts were unzipped and searched with the same scan on 2026-12-23" in text
    assert "the one hit in the archive of the evaluation reports" in criterion["figures"]


def test_every_replacement_of_text_is_used() -> None:
    """A replacement that matches nothing would leave an earlier sentence standing."""
    texts = [_read(name, writer.EARLIER) for name in writer.LISTS]
    for old, _ in writer.RENAMED:
        assert any(old in text for text in texts), old


@pytest.mark.parametrize("kind", ["names", "figures", "a second match", "another figure", "no match"])
def test_a_740_scan_that_differs_from_the_reviewed_one_is_refused(kind: str) -> None:
    """The new archive is stored uncompressed, so the scan reads its files; it has one reviewed match."""
    report = _report_740()
    if kind == "a second match":
        report["figures"][LABEL][ARCHIVE] = 2
    elif kind == "another figure":
        other = next(label for label in report["figures"] if label != LABEL)
        report["figures"][other][ARCHIVE] = 1
    elif kind == "no match":
        del report["figures"][LABEL][ARCHIVE]
    else:
        report[kind]["a new label"] = {"a/member.tsv": 1}
    with pytest.raises(ValueError, match="740 scan"):
        writer.list_740(report, _plot_text(), _read("740", writer.EARLIER))


def test_a_740_scan_that_did_not_read_the_reports_archive_is_refused() -> None:
    report = _report_740()
    report["skipped_large"].append({"path": ARCHIVE, "size_bytes": 4097919})
    with pytest.raises(ValueError, match="740 scan"):
        writer.list_740(report, _plot_text(), _read("740", writer.EARLIER))


@pytest.mark.parametrize(
    "change",
    [
        {"files_read": writer.PLOT_TEXT_FILES - 1},
        {"skipped_large": [{"path": "rule_components.txt", "size_bytes": 1}]},
        {"figures": {"a figure": {"factor_selection_f1.txt": 1}}},
        {"names": {"a file name": {"rule_components.info.txt": 2}}},
    ],
)
def test_a_scan_of_the_plot_text_that_is_incomplete_or_finds_something_is_refused(change: dict[str, Any]) -> None:
    """The stage scan cannot read the compressed streams of the two PDF files, so the list rests on this scan."""
    with pytest.raises(ValueError, match="plot text"):
        writer.list_740(_report_740(), _plot_text(**change), _read("740", writer.EARLIER))


def test_a_label_without_a_file_in_the_plot_text_is_no_match() -> None:
    writer.check_plot_text(_plot_text(figures={"a figure": {}}))


@pytest.mark.parametrize(
    "change",
    [
        {"hits": {}},
        {"errors": {"a/member.tsv": "unreadable"}},
        {"every_member_read_whole": False},
        {"bound_to_candidate": False},
        {"candidate_id": "mga-deposit-2026-12-23"},
    ],
)
def test_another_private_strings_report_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="private strings"):
        writer.list_private({**_private_report(), **change}, _read("private", writer.EARLIER))


@pytest.mark.parametrize("case", ["a hit", "another part", "a second placeholder", "a part without its match"])
def test_another_private_string_in_the_reports_archive_is_refused(case: str) -> None:
    """Only the two reviewed placeholders are accepted; any other match in the archive needs a review."""
    report = copy.deepcopy(_private_report())
    parts = report["not_counted"][ARCHIVE]
    if case == "a hit":
        report["hits"][ARCHIVE] = {"outputs/a/summary.json": {"home_path": {"count": 1, "distinct": 1}}}
    elif case == "another part":
        parts["outputs/a/summary.json"] = {"placeholder": {"count": 1}}
    elif case == "a second placeholder":
        parts["README.txt"]["placeholder"]["count"] = 2
    else:
        del parts["README.txt"]
    with pytest.raises(ValueError, match="private strings"):
        writer.list_private(report, _read("private", writer.EARLIER))
