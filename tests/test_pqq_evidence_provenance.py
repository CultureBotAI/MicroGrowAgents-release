"""PQQ evidence provenance chart: the edge table, the coverage check, refusals and the record.

The reproduction record pins the generator's bytes, so an edit to the generator alone must
run this module (the reason given in #1563). It does so because this module names the
generator, and pull requests run the modules that name a file they change
(scripts/select_pr_tests.py, #1877).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
from typing import Any

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from matplotlib.text import Text
import pytest

from scripts.adhoc import record_pqq_evidence_agent_run_20261203 as recorder
from scripts.figures import pqq_evidence_provenance as port

REPO_ROOT = Path(__file__).resolve().parents[1]
RECORD = REPO_ROOT / "provenance" / "reproduction" / "pqq_evidence_provenance_2026-11-19.json"
CURRENT = REPO_ROOT / "provenance" / "reproduction" / "pqq_evidence_provenance_2026-12-08.json"
RECORD_20261203 = REPO_ROOT / "provenance" / "reproduction" / "pqq_evidence_provenance_2026-12-03.json"
RECORD_HASHES = REPO_ROOT / port.RECORD / "record_hashes.json"
EDGES_SHA256 = "c3b4312c46048b849613d801f35a0cb23a97b40ee991e0645ea620b71e29ae2d"
EDGES_SHA256_20261203 = "ccbf2921b2287d9550062b7e9705d36de757bd42105d8575a161ab4d53368d06"
EDGES_SHA256_20261119 = "95254e833a7fbabcd73232c752452de3f405eb2cfc3ede59439baa13e085972d"

PINNED_EDGES = [
    ("kg", "Embedding_Similarity", "solid"),
    ("llm", "Embedding_Similarity", "solid"),
    ("kg", "Genome_Annotation", "solid"),
    ("lit", "Genome_Annotation", "solid"),
    ("kg", "Metabolic_Gap_Analysis", "solid"),
    ("lit", "Metabolic_Gap_Analysis", "solid"),
    ("kg", "C1_Pathway", "solid"),
    ("lit", "C1_Pathway", "solid"),
    ("lit", "Published_Media", "solid"),
    ("kg", "Established_Biochemistry", "solid"),
    ("lit", "Established_Biochemistry", "solid"),
    ("llm", "LLM_Inference", "solid"),
]
MARKED = [
    "Embedding_Similarity", "Genome_Annotation", "Metabolic_Gap_Analysis", "C1_Pathway",
    "Published_Media", "Established_Biochemistry", "LLM_Inference",
]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tracked_root(tmp_path: Path) -> Path:
    """A minimal checkout holding only the tracked inputs, as the public clean tree does."""
    root = tmp_path / "root"
    for key in port.INPUTS:
        relative = port.INPUTS[key][0]
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO_ROOT / relative, root / relative)
    return root


def test_edge_table_is_pinned() -> None:
    """Twelve edges, in this order, each cited in the record; every support string is non-empty."""
    assert [(c, k, s) for c, k, s, _ in port.EDGES] == PINNED_EDGES
    assert all(support.strip() for *_, support in port.EDGES)
    assert {c for c, *_ in port.EDGES} <= {key for key, *_ in port.COMPONENTS}


def test_edge_table_bytes_are_pinned(tmp_path: Path) -> None:
    """The written table keeps csv's CRLF line ends and hashes to the recorded value."""
    port.write_edges(tmp_path / port.EDGES_NAME)
    data = (tmp_path / port.EDGES_NAME).read_bytes()
    assert data.count(b"\r\n") == len(port.EDGES) + 1
    assert hashlib.sha256(data).hexdigest() == EDGES_SHA256


def test_coverage_holds_for_the_record() -> None:
    """Every marked category has an edge, and each solid edge a source in the record."""
    values, _ = port.load_and_check(REPO_ROOT)
    assert [c for c, _, _ in port.COLUMNS if values[c]] == MARKED
    assert port.check_coverage(values) == 7
    covered = {k for _, k, _, _ in port.EDGES}
    assert set(MARKED) == covered


def test_coverage_refuses_a_marked_category_without_an_edge(monkeypatch: pytest.MonkeyPatch) -> None:
    values, _ = port.load_and_check(REPO_ROOT)
    monkeypatch.setattr(port, "EDGES", [e for e in port.EDGES if e[1] != "Published_Media"])
    with pytest.raises(SystemExit, match="Published_Media is marked but has no line"):
        port.check_coverage(values)


def test_the_first_of_two_entries_with_one_name_is_read() -> None:
    """#1909: the record names this category twice, and only the first entry holds its sources."""
    _, record = port.load_and_check(REPO_ROOT)
    assert [source["type"] for source in record["Established_Biochemistry"]["sources"]] == [
        "KG-Microbe", "Biochemistry", "Literature"]


def test_an_edge_to_an_unmarked_category_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(port, "EDGES", [*port.EDGES, ("kg", "TCA_Pathway", "solid", "x")])
    with pytest.raises(SystemExit, match="edge to unmarked TCA_Pathway"):
        port.load_and_check(REPO_ROOT)


def test_a_solid_edge_must_match_a_cited_source_type(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(port, "EDGES", [*port.EDGES, ("llm", "Published_Media", "solid", "x")])
    with pytest.raises(SystemExit, match="llm->Published_Media"):
        port.load_and_check(REPO_ROOT)


def test_an_edge_the_record_does_not_cite_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """#2044: the chart draws what the record cites; content the run never opened has no edge."""
    monkeypatch.setattr(port, "EDGES", [*port.EDGES, ("kg", "Genome_Annotation", "dashed", "x")])
    with pytest.raises(SystemExit, match="kg->Genome_Annotation: only edges the record cites are drawn"):
        port.load_and_check(REPO_ROOT)


def test_a_changed_input_is_refused(tmp_path: Path) -> None:
    root = _tracked_root(tmp_path)
    tsv = root / port.INPUTS["tsv"][0]
    tsv.write_bytes(tsv.read_bytes().replace(b"\t1\n", b"\t0\n"))
    with pytest.raises(SystemExit, match="tsv: .* changed"):
        port.load_and_check(root)


def test_run_from_tracked_inputs_writes_outputs_and_refuses_overwrite(tmp_path: Path) -> None:
    """The clean-tree case: tracked inputs only, the edge table reproduces, reruns are refused."""
    root = _tracked_root(tmp_path)
    summary = port.run(root, tmp_path / "out")
    assert "bakta_full_table_checked" not in summary
    assert summary["edges"] == 12
    assert summary["marked_categories"] == 7
    assert summary["marked_category_names"] == MARKED
    assert summary["outputs_sha256"][port.EDGES_NAME] == EDGES_SHA256
    assert (tmp_path / "out" / port.FIGURE_NAME).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert (tmp_path / "out" / port.FIGURE_NAME.replace(".png", ".pdf")).read_bytes().startswith(b"%PDF-")
    assert summary["generator_sha256"] == _sha256(REPO_ROOT / "scripts" / "figures" / "pqq_evidence_provenance.py")
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        port.run(root, tmp_path / "out", figure=False)


def test_no_figure_run_refuses_a_directory_that_already_holds_a_png(tmp_path: Path) -> None:
    """#1657: --no-figure must not adopt a PNG it did not draw."""
    out = tmp_path / "out"
    out.mkdir()
    (out / port.FIGURE_NAME).write_bytes(b"\x89PNG\r\n\x1a\n")
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        port.run(_tracked_root(tmp_path), out, figure=False)
    assert sorted(p.name for p in out.iterdir()) == [port.FIGURE_NAME]


@pytest.mark.parametrize("name", port.OUTPUT_NAMES)
def test_a_dangling_symlink_at_an_output_name_is_refused(tmp_path: Path, name: str) -> None:
    """#1657: nothing is written through a dangling symlink, and nothing is written at all."""
    out, target = tmp_path / "out", tmp_path / "elsewhere" / "victim"
    out.mkdir()
    (out / name).symlink_to(target)
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        port.run(_tracked_root(tmp_path), out)
    assert not target.exists()
    assert [p.name for p in out.iterdir()] == [name]


def test_current_record_is_a_run_of_the_current_generator() -> None:
    """It is the run's own summary, so its generator, inputs, edges and boxes are this file's."""
    record = json.loads(CURRENT.read_text(encoding="utf-8"))
    assert record["generator_sha256"] == _sha256(REPO_ROOT / "scripts" / "figures" / "pqq_evidence_provenance.py")
    assert record["inputs_sha256"] == {key: digest for key, (_, digest) in port.INPUTS.items()}
    assert record["outputs_sha256"][port.EDGES_NAME] == EDGES_SHA256
    assert record["components"] == port.component_table()
    assert record["edges"] == len(port.EDGES) == 12
    assert record["marked_category_names"] == MARKED


def test_the_record_of_2026_12_03_keeps_the_drawing_with_the_two_boxes_the_run_never_opened() -> None:
    """History (#2044): that drawing had five boxes; two were not the agent's work and had dashed edges."""
    assert _sha256(RECORD_20261203) == "65fd3bff94453305eaf2945649a76e4bc197fc7c0a93d64b1386f0932c079b9a"
    record = json.loads(RECORD_20261203.read_text(encoding="utf-8"))
    assert record["edges"] == 15 and record["outputs_sha256"][port.EDGES_NAME] == EDGES_SHA256_20261203
    assert [row["component"] for row in record["components"] if not row["agent"]] == ["bakta", "facts"]


def test_every_box_is_the_recorded_agents_work_and_has_a_resource() -> None:
    """#2044: three boxes, each the recorded Claude agent's work; no agent of this repository ran."""
    table = {row["component"]: row for row in port.component_table()}
    assert list(table) == ["kg", "lit", "llm"]
    assert all(row["agent"] and row["resources"] for row in table.values())
    assert {component for component, *_ in port.RESOURCES} == set(table)
    run = json.loads((REPO_ROOT / port.INPUTS["agent_run"][0]).read_text(encoding="utf-8"))
    assert not any(entry["ran"] for entry in run["agents_of_this_repository"].values())
    assert all(entry["equals_tracked_copy"] for entry in run["evidence_files_written"].values())


def test_an_agent_label_needs_an_entry_and_the_recorded_model(monkeypatch: pytest.MonkeyPatch) -> None:
    with monkeypatch.context() as patch:
        patch.setattr(port, "COMPONENTS", [*port.COMPONENTS, ("other", "Another\nbox", port.AGENT, "#000000")])
        with pytest.raises(SystemExit, match="labelled as the agent's work without an entry"):
            port.load_and_check(REPO_ROOT)
    with monkeypatch.context() as patch:
        patch.setattr(port, "COMPONENTS", [(key, title, "no agent or tool", colour) for key, title, _, colour in port.COMPONENTS])
        with pytest.raises(SystemExit, match="labelled as the agent's work without an entry"):
            port.load_and_check(REPO_ROOT)
    monkeypatch.setattr(port, "AGENT_MODEL", "another-model")
    with pytest.raises(SystemExit, match="not another-model"):
        port.load_and_check(REPO_ROOT)


@pytest.mark.parametrize("kind", ["graph search", "literature search"])
def test_an_agent_box_without_a_recorded_search_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    root = _tracked_root(tmp_path)
    path = root / port.INPUTS["agent_run"][0]
    run = json.loads(path.read_text(encoding="utf-8"))
    run["searches"] = [entry for entry in run["searches"] if entry["kind"] != kind]
    path.write_text(json.dumps(run), encoding="utf-8")
    monkeypatch.setitem(port.INPUTS, "agent_run", (port.INPUTS["agent_run"][0], _sha256(path)))
    with pytest.raises(SystemExit, match=f"no {kind}"):
        port.load_and_check(root)


def test_drawing_fits_the_format() -> None:
    """6.5 in wide, at most 4.6 in tall, no text under 6 pt, and arrows clear of other boxes and all text."""
    values, _ = port.load_and_check(REPO_ROOT)
    fig, _ = port.draw(values)
    width, height = fig.get_size_inches()
    assert width == 6.5 and height <= 4.6
    fig.canvas.draw()
    texts = [text for text in fig.findobj(Text) if text.get_text().strip()]
    assert min(text.get_fontsize() for text in texts) >= 6
    labels = [text.get_window_extent() for text in texts]
    boxes = [box.get_window_extent() for box in fig.findobj(FancyBboxPatch) if box.get_visible()]
    assert len(boxes) == len(port.COMPONENTS) + len(port.RESOURCES)
    for label in labels:
        assert fig.bbox.x0 <= label.x0 and label.x1 <= fig.bbox.x1 and fig.bbox.y0 <= label.y0 and label.y1 <= fig.bbox.y1
        for box in boxes:  # a label is inside a box or outside it, never across its edge
            inside = box.x0 <= label.x0 and label.x1 <= box.x1 and box.y0 <= label.y0 and label.y1 <= box.y1
            assert inside or not box.overlaps(label)
    for i, first in enumerate(labels):
        assert not any(first.overlaps(second) for second in labels[i + 1:])
    arrows = fig.findobj(FancyArrowPatch)
    assert len(arrows) == len(port.EDGES) + len(port.RESOURCES)
    for arrow in arrows:
        (x0, y0), (x1, y1) = arrow.axes.transData.transform(arrow._posA_posB)
        for step in range(1, 100):
            x, y = x0 + (x1 - x0) * step / 100, y0 + (y1 - y0) * step / 100
            assert not any(area.contains(x, y) for area in [*labels, *boxes])
    plt.close(fig)


def test_resource_arrows_have_their_own_style() -> None:
    """The legend's "cited in the record" covers arrows to categories; the record names no model."""
    values, _ = port.load_and_check(REPO_ROOT)
    fig, _ = port.draw(values)
    arrows: list[Any] = [patch for patch in fig.axes[0].patches if isinstance(patch, FancyArrowPatch)]
    resource_row = max(arrow._posA_posB[0][1] for arrow in arrows)
    styles: dict[str, set[str]] = {"resource": set(), "category": set()}
    for arrow in arrows:
        kind = "resource" if arrow._posA_posB[0][1] == resource_row else "category"
        styles[kind].add(str(arrow.get_linestyle()))
    labels = [text.get_text() for text in fig.axes[0].get_legend().get_texts()]
    plt.close(fig)
    assert len(styles["resource"]) == 1 and len(styles["category"]) == 1 and not styles["resource"] & styles["category"]
    assert "Resource searched or used" in labels and "Cited in the PQQ evidence record" in labels
    assert not any("not cited" in label for label in labels)  # #2044: no arrow for content the run never opened


def test_the_middle_row_is_labelled_as_the_agents_steps() -> None:
    """#2044: no box is a separate tool, so the row label names none (owner, 2026-12-08)."""
    values, _ = port.load_and_check(REPO_ROOT)
    fig, _ = port.draw(values)
    drawn = {" ".join(text.get_text().split()) for text in fig.findobj(Text)}
    plt.close(fig)
    assert {"Agent steps", "Data resources"} <= drawn
    assert not any("tool" in text.lower() for text in drawn)


def test_every_input_is_the_pinned_one() -> None:
    """The names are written out so that a PR editing only an input runs this module."""
    assert {Path(relative).name for relative, _ in port.INPUTS.values()} == {
        "evidence_sources_pqq.tsv", "pqq_evidence_details.json", "pqq_evidence_agent_run_2026-02-25.json"}
    for relative, digest in port.INPUTS.values():
        assert _sha256(REPO_ROOT / relative) == digest


def test_the_run_record_says_the_prompt_expected_every_mark() -> None:
    run = json.loads((REPO_ROOT / port.INPUTS["agent_run"][0]).read_text(encoding="utf-8"))
    expected = run["categories_the_prompt_expected_to_score_1"]
    assert len(expected) == run["prompt_expected_total"] == 8
    assert set(MARKED) < set(expected)


@pytest.mark.parametrize(("command", "started"), [
    ('head -1 "a b" && grep -i "x\\|y" f | head -20', ["grep", "head"]),
    ("ls; ", ["ls"]),
    ("mkdir d\nFOO=1 wc -l f &", ["mkdir", "wc"]),
    ("python3 -m json.tool f > /dev/null", ["python3 -m json.tool"]),
    ("python3 -c 'secret'", ["python3"]),
])
def test_recorder_lists_the_programs_a_command_starts(command: str, started: list[str]) -> None:
    assert recorder.programs([command]) == started


def test_record_of_the_port_keeps_the_drawing_it_compared() -> None:
    """The 2026-11-19 record is history: it compares the one-layer drawing with the session's."""
    record = json.loads(RECORD.read_text(encoding="utf-8"))
    assert record["generator"] == {"path": "scripts/figures/pqq_evidence_provenance.py", "wrote_the_recorded_runs": True,
                                   "sha256": "4f220418350d5177c4a1981efc0626686e7baa47f63ac25ad31433e406728be6"}
    assert record["original_generator"]["sha256"] == (
        "d0d13832b706d1f95721aadcd96790d4c0e612e9871488fc1bc25bcf79350da9"
    )
    assert hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest() == (
        "614db14a1725a1c05d6bf9fe5ba4eecd5d021fa28047246acc31a6fb172eb406"
    )
    assert len(record["edges"]) == 13
    assert record["marked_categories"] == 7 and record["marked_category_names"] == MARKED
    edges = record["outputs"]["edges_hatched.tsv"]
    assert edges["byte_identical"] is True
    assert edges["sha256"] == edges["original_sha256"] == EDGES_SHA256_20261119
    png = record["outputs"]["pqq_evidence_provenance_hatched.png"]
    assert png["original_sha256"] == "1541694bfa1cbbecfc0a8a359fe0be443a7f768e01966c2e61b87652e540975e"
    assert png["session_library_versions"]["byte_identical"] is True
    assert png["session_library_versions"]["sha256"] == png["original_sha256"]
    session_env = png["session_library_versions"]["environment"]
    assert {k: session_env[k] for k in ("matplotlib", "numpy", "pillow")} == {
        "matplotlib": "3.11.2", "numpy": "2.5.2", "pillow": "12.3.0"}
    assert record["json_categories_not_drawn"] == {"CHEBI_Classification": 1}
    assert record["json_summary_total_score"] == 8
    assert png["locked_environment"]["byte_identical_to_original_generator_same_environment"] is True
    assert "/Users/" not in RECORD.read_text(encoding="utf-8")


def test_record_copies_are_the_tracked_files() -> None:
    """Each tracked copy hashes to its recorded original; left-out files are hashed, not tracked."""
    hashes = json.loads(RECORD_HASHES.read_text(encoding="utf-8"))
    assert sorted(hashes["copies"]) == ["evidence_sources_pqq.tsv", "pqq_evidence_details.json"]
    for name, entry in hashes["copies"].items():
        assert _sha256(REPO_ROOT / port.RECORD / name) == entry["sha256"]
        assert entry["original_path"].startswith("data/designs/MP_plus/MP_plus_PQQ_baseline_evidence/")
    assert sorted(hashes["left_out"]) == ["FILE_MANIFEST.md", "README.md", "SUMMARY.md", "provenance.md"]
    for name in hashes["left_out"]:  # #1653: the narrative files disagree with the TSV and the JSON
        assert not (REPO_ROOT / port.RECORD / name).exists()
    assert hashes["left_out"]["README.md"]["sha256"] == (
        "ff3fa35492c598027594183dcbf4686f33e8c249c3ee841138ddcd7a71c8c5e3")
    # #1662: the narrative files' reason asserts a clean scan; the helper enforced and recorded it.
    scans = hashes["locator_scan"]["left_out"]
    assert sorted(scans) == ["FILE_MANIFEST.md", "README.md", "SUMMARY.md"]
    assert all(count == 0 for counts in scans.values() for count in counts.values())
    excerpt = hashes["bakta"]["excerpt"]
    assert excerpt["rows_kept"] == 7
    # #2044: the chart no longer reads the excerpt; it stays tracked for the record of 2026-12-03.
    # #2048: its name is written out so that a PR editing only the excerpt runs this module.
    assert Path(excerpt["path"]).name == "SAMN02604258_bakta_pqq_rows.tsv"
    assert _sha256(REPO_ROOT / excerpt["path"]) == excerpt["sha256"] == (
        "17b4a8c7e243694c778cf8e3f1c67e1ffa5e704645a7eadb58546a314a3eec7f")
    assert hashes["bakta"]["full_table"]["sha256"] == "f49868b493183cd46a2fce6b7cfc9d1162e0052dc95b19a4a4c32cc2fb75b0b6"
    assert (excerpt["software"], excerpt["database"]) == ("v1.12.0", "v6.0, light")
    assert all(v == 0 for k, v in hashes["locator_scan"]["files_per_class"].items())
    assert "/Users/" not in RECORD_HASHES.read_text(encoding="utf-8")
