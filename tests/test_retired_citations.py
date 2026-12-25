"""A tracked document must not cite a RETIRED output as if it were current (#244).

WHY THIS EXISTS. `outputs/round2_3way_pareto/` and `outputs/round2_mc_pareto/` have carried
`RETIRED.md` / `RETRACTED_PAIRING.md` inside them since 2026-07-27. That marking is good,
detailed, and placed where a reader arrives LAST — after choosing the directory from the
README or STATUS.md and citing it.

The sequence that actually happens is: read a document, pick a directory, cite it. The
warning sits at step 3. So both documents presented withdrawn analyses as ordinary outputs
for a week, and #239 existed because STATUS.md did exactly that with the 8 joint winners.

The fix was to annotate two documents by hand. This is the part that stops it recurring:
status must travel with the citation, and something other than a person re-reading has to
notice when it does not.
"""

from __future__ import annotations

import pytest

from microgrowagents.analysis.retired_citations import (
    MARKER_FILES,
    RETIREMENT_WORDS,
    citation_problems,
    retired_directories,
)


class TestRetiredDirectoryDiscovery:
    def test_finds_a_directory_carrying_a_marker(self, tmp_path) -> None:
        d = tmp_path / "outputs" / "round2_thing"
        d.mkdir(parents=True)
        (d / "RETIRED.md").write_text("# retired\n")
        assert retired_directories(tmp_path) == {"outputs/round2_thing"}

    def test_ignores_a_directory_without_one(self, tmp_path) -> None:
        d = tmp_path / "outputs" / "round2_fine"
        d.mkdir(parents=True)
        (d / "result.tsv").write_text("x\n")
        assert retired_directories(tmp_path) == set()

    def test_ignores_datestamped_archives(self, tmp_path) -> None:
        """A `_PRE_..._20260727` directory announces its status in its NAME.

        Those are the artifact-loss ledger's archives; they are supposed to be retained
        and are never cited as current. Flagging them would make the check noisy on
        exactly the artifacts the repository deliberately keeps, and a noisy check gets
        switched off.
        """
        d = tmp_path / "outputs" / "round2_thing_PRE_RELABEL_20260727"
        d.mkdir(parents=True)
        (d / "WHY_ARCHIVED.md").write_text("# archived\n")
        assert retired_directories(tmp_path) == set()


class TestCitationChecking:
    @staticmethod
    def _repo(tmp_path, doc_text: str):
        d = tmp_path / "outputs" / "round2_retired"
        d.mkdir(parents=True)
        (d / "RETIRED.md").write_text("# retired\n")
        (tmp_path / "DOC.md").write_text(doc_text)
        return tmp_path

    def test_bare_citation_is_a_problem(self, tmp_path) -> None:
        repo = self._repo(tmp_path, "See `outputs/round2_retired/` for the winners.\n")
        problems = citation_problems(repo)
        assert len(problems) == 1
        assert problems[0].path.name == "DOC.md"
        assert problems[0].directory == "outputs/round2_retired"

    @pytest.mark.parametrize("word", sorted(RETIREMENT_WORDS))
    def test_a_citation_carrying_the_status_is_accepted(self, tmp_path, word: str) -> None:
        """Every accepted word is tested, not one representative.

        A word silently dropped from the set would make correctly-annotated prose start
        failing, and the usual response to that is to weaken the check.
        """
        repo = self._repo(tmp_path, f"`outputs/round2_retired/` — {word} 2026-07-29.\n")
        assert citation_problems(repo) == []

    def test_status_on_a_nearby_line_is_accepted(self, tmp_path) -> None:
        """Prose wraps. The marker is often on the line after the path."""
        repo = self._repo(
            tmp_path,
            "- `outputs/round2_retired/` — joint Pareto.\n"
            "  **RETIRED 2026-07-29; do not cite.** Superseded by the same-well axis.\n",
        )
        assert citation_problems(repo) == []

    def test_a_quoted_correction_is_accepted(self, tmp_path) -> None:
        """STATUS.md quotes the superseded wording, then explains it.

        That is a correction doing its job, and it necessarily contains the old bare
        citation. Flagging it would make an accurate record unfixable — the same trap the
        retired-phrasings gate documents.
        """
        repo = self._repo(
            tmp_path,
            'This previously read *"See `outputs/round2_retired/`."* That is the RETIRED\n'
            "three-way frontier and was removed on 2026-07-29.\n",
        )
        assert citation_problems(repo) == []

    def test_outputs_tree_is_not_scanned(self, tmp_path) -> None:
        """The markers live INSIDE outputs/; scanning them would flag every marker file."""
        repo = self._repo(tmp_path, "ok\n")
        (repo / "outputs" / "round2_retired" / "NOTE.md").write_text(
            "see outputs/round2_retired/ for details\n"
        )
        assert citation_problems(repo) == []


def test_the_repository_has_no_unmarked_citation_of_a_retired_output() -> None:
    """The production assertion.

    Skips rather than passes when `outputs/` is absent: the retirement markers live there,
    so with no outputs tree there is nothing to discover and a green result would mean
    only that the check could not look — the vacuous-gate failure of #109.
    """
    from pathlib import Path

    repo = Path(__file__).resolve().parents[1]
    if not (repo / "outputs").is_dir():
        pytest.skip("outputs/ absent (gitignored) — nothing to discover, so this cannot check")

    retired = retired_directories(repo)
    if not retired:
        pytest.skip("no directory carries a retirement marker — nothing to enforce")

    problems = citation_problems(repo)
    assert not problems, "tracked documents cite retired outputs without saying so:\n" + "\n".join(
        f"  {p.path.relative_to(repo)}:{p.line_number} cites {p.directory} — {p.line.strip()[:90]}"
        for p in problems
    )


def test_marker_filenames_are_not_empty() -> None:
    """A guard whose marker list emptied would discover nothing and pass everywhere."""
    assert MARKER_FILES and RETIREMENT_WORDS
