"""#1837: ART's agent record is true for the run the release reports.

`agent:art` serves the 590 nm run (the only ART run in the release) and, in the development
record, the earlier run. Its version text is about the 590 nm run, and says that ART's public
repository does not hold that commit; the earlier run's own activity says its version was not
recorded. The record's repository address resolves, and it no longer says it acted on behalf
of one person, since the runs were associated with different people and each run's activity
records them. Rounds 2 and 3 share one record.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from microgrowagents.provenance import builder
from scripts.adhoc import round2_release_view_1805 as release
from tests.release_tree import declared_manifest

REPO = Path(__file__).resolve().parents[1]
HAS_ROUND3 = importlib.util.find_spec("microgrowagents.provenance.builder.round3") is not None


@pytest.fixture(scope="module")
def round2() -> dict:
    return dict(builder.build_all())["round2_manifest.yaml"]


def _art(manifest: dict) -> dict:
    (found,) = [a for a in manifest["agents"] if a["agent_id"] == "agent:art"]
    return found


def _view(round2: dict) -> dict:
    """The release view. In the public tree the shipped builder is already stripped (#1805)."""
    if declared_manifest() is not None:
        return round2
    view, _ = release.release_view(round2)
    return view


def test_the_version_text_is_about_the_590_run(round2: dict) -> None:
    version = _art(round2)["version"]
    assert version != "not recorded"
    assert version.startswith("590 nm run: commit ac26b2a of ART's source")
    assert "one uncommitted local change" in version
    # the public repository at repository_url does not hold that commit; say so, with the check
    assert "public repository held no commit with that hash" in version
    assert "2026-11-29" in version and "gap:r2_art_590_run_not_held" in version


def test_the_released_record_names_nothing_the_release_drops(round2: dict) -> None:
    art = _art(_view(round2))
    assert art == _art(round2)
    dropped = release.dropped_ids()
    for field in ("version", "description"):
        assert not [identifier for identifier in dropped if identifier in art[field]], field
    # the release holds only the 590 nm run, so the record speaks of no other
    assert "earlier" not in art["version"].lower()
    assert "development record" not in art["version"]


def test_the_earlier_run_says_its_version_was_not_recorded(round2: dict) -> None:
    """The earlier ART run is kept only in the development record (#1805). It is found here as
    the ART run the release view drops, so this public test does not name it (#1857)."""
    dropped = set(release.dropped_ids())
    earlier = [
        a
        for a in round2["activities"]
        if "agent:art" in a.get("was_associated_with", []) and a["activity_id"] in dropped
    ]
    if declared_manifest() is not None:
        assert earlier == [], "the release drops the earlier run"
        return
    (run,) = earlier
    assert "ART's version for this run was not recorded (#1314)" in run["description"]


def test_the_repository_address_is_art_public_repository(round2: dict) -> None:
    assert _art(round2)["repository_url"] == "https://github.com/JBEI/ART"


def test_no_single_person_is_named_for_every_run(round2: dict) -> None:
    art = _art(round2)
    assert "acted_on_behalf_of" not in art
    runs = [a for a in round2["activities"] if "agent:art" in a.get("was_associated_with", [])]
    # each ART run's activity is associated with at least one agent besides ART
    assert runs and all(len(a["was_associated_with"]) >= 2 for a in runs)


@pytest.mark.skipif(not HAS_ROUND3, reason="the public tree leaves the Round-3 builder out (#1670)")
def test_rounds_2_and_3_share_one_record(round2: dict) -> None:
    round3 = builder.build_round3(round2)
    assert _art(round3) == _art(round2)


def test_the_readme_says_which_run_its_art_line_describes() -> None:
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    (line,) = [entry for entry in readme.splitlines() if entry.startswith("**Recommendation:**")]
    assert "ac26b2a" in line and "590 nm run" in line
    assert "public repository held no commit with that hash" in line
    assert "the runs recorded no tag or digest" in line
    assert "whose commit was not recorded" not in line
