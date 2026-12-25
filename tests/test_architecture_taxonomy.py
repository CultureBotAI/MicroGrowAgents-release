"""Guard manuscript Figure 1 against doc/code/figure drift.

These tests pin the architecture taxonomy that Figure 1 renders: seven functional
categories, 29 documented agents (each backed by a real class in the live code),
and an internally consistent skill count. If someone adds/removes/renames an
agent without updating ``docs/AGENTS_SKILLS_TOOLS.md`` (or vice versa), or the
committed taxonomy JSON / SVG falls out of sync, these fail.

Run: ``uv run pytest tests/test_architecture_taxonomy.py -v``
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "validate_architecture_taxonomy.py"
TAXONOMY_JSON = REPO_ROOT / "docs" / "architecture" / "architecture_taxonomy.json"


def _load_module():
    spec = importlib.util.spec_from_file_location("validate_architecture_taxonomy", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    # Register before exec so @dataclass can resolve annotations via sys.modules.
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def vat():
    return _load_module()


@pytest.fixture(scope="module")
def tax(vat):
    return vat.parse_taxonomy()


def test_seven_functional_categories(tax):
    assert tax.n_categories == 7
    expected = [
        "Knowledge & Database", "Modeling", "Chemistry & Analysis", "Media Design",
        "Experimental Design", "Evidence & Enrichment", "Analysis & Interpretation",
    ]
    assert [c.name for c in tax.categories] == expected


def test_agent_count(tax):
    # Manuscript-release agent count (held-back experimental agents excluded).
    assert tax.n_agents == 24


def test_every_agent_exists_in_code(vat, tax):
    """Doc agents must map to real files + classes in the live code."""
    assert vat.cross_check_code(tax) == []


def test_no_hard_invariant_failures(vat, tax):
    assert vat.validate(tax) == []


def test_canonical_skill_count_is_generated_and_matches_the_figure_pin(vat):
    """#721: the 43 is computed from the registry the runtime uses, and the Figure 1
    pin must agree with it -- a drift fails here, not in a caption."""
    release = vat.registry_release_skills()
    assert len(release) == vat.EXPECTED_SKILLS == 43


def test_skill_breakdown_separates_science_from_development(vat):
    release = vat.registry_release_skills()
    b = vat.skill_breakdown(release)
    assert sum(b.values()) == len(release)
    assert b == {"scientific": 30, "infrastructure": 3, "development_meta": 10}
    assert set(release.values()) <= set(vat.SKILL_BUCKETS), "a registry category has no bucket"
    dev = {n for n, c in release.items() if vat.SKILL_BUCKETS[c] == "development_meta"}
    assert {"code-review", "test-driven-development", "create-skill", "review-schema"} <= dev


def test_doc_catalog_enumerates_exactly_the_registry_release_set(vat, tax):
    """#721: 43 / 45 / 44 were three different populations. Now the catalog must list
    the registry set exactly; the only excess is the named cross-listing."""
    release = set(vat.registry_release_skills())
    assert tax.catalog_skills == release
    assert tax.skills_unique == 43
    assert tax.duplicate_skills == ["recommend-media-comprehensive"]
    assert tax.skills_listed == 44
    assert vat.cross_check_counts(tax) == []
    assert all(g.skills for g in tax.skill_groups), "an empty skill group was emitted (#783)"


def test_an_unmapped_registry_category_is_a_named_error_not_a_keyerror(vat):
    with pytest.raises(ValueError, match="registry category 'newcat' \\(skill 'x'\\) has no bucket"):
        vat.skill_breakdown({"x": "newcat"})


def test_concept_legend_totals_must_equal_the_generated_counts(vat, tax, concept):
    """#785: the Figure 1 legend's totals were a second hand copy of the counts."""
    assert vat.cross_check_counts(tax, concept) == []
    stale = dict(concept, totals={"agents": 25, "skills": 44, "categories": 7})
    problems = vat.cross_check_counts(tax, stale)
    assert any("totals.agents = 25" in p for p in problems) and any("totals.skills = 44" in p for p in problems)


def test_the_counts_block_carries_one_skill_count_and_labels_the_rest(tax):
    counts = tax.to_dict()["counts"]
    assert counts["skills"] == 43
    assert counts["skills_scientific"] + counts["skills_infrastructure"] + counts["skills_development_meta"] == 43
    assert "skills_listed" not in counts and "skills_unique" not in counts
    assert counts["doc_catalog_unique"] == 43 and counts["doc_catalog_listed"] == 44


def test_committed_taxonomy_json_in_sync(tax):
    """The checked-in JSON must equal a fresh parse of the doc."""
    assert TAXONOMY_JSON.exists(), "run scripts/validate_architecture_taxonomy.py"
    committed = json.loads(TAXONOMY_JSON.read_text(encoding="utf-8"))
    assert committed == tax.to_dict()


# --- Conceptual Figure 1 (the framework diagram) ---------------------------

CONCEPT_SVG = REPO_ROOT / "docs" / "architecture" / "microgrow_agents_architecture_fig1_concept.svg"


@pytest.fixture(scope="module")
def concept(vat):
    return vat.load_concept()


def test_concept_spec_is_valid(vat, concept):
    """The conceptual spec must convey the full input→agents→tasks→learn arc."""
    assert vat.validate_concept(concept) == []


def test_concept_includes_previously_missing_parts(concept):
    """The three gaps found in the template must now be represented."""
    layer_names = {ly["name"] for ly in concept["layers"]}
    all_boxes = {b for ly in concept["layers"] for b in ly["boxes"]}
    assert "Chemistry & Properties" in all_boxes
    assert "EXPERIMENTAL DESIGN & OPTIMIZATION" in layer_names
    assert "EXPERIMENTAL ANALYSIS & INTERPRETATION" in layer_names
    # Research Auditor restored as a cross-cutting support service
    assert "Research Auditor" in all_boxes
    # DBTL feedback loop closes Learn -> Design
    assert concept["feedback"]["from"] == "EXPERIMENTAL ANALYSIS & INTERPRETATION"
    assert concept["feedback"]["to"] == "EXPERIMENTAL DESIGN & OPTIMIZATION"


@pytest.mark.skipif(not CONCEPT_SVG.exists(), reason="Conceptual Figure 1 not generated yet")
def test_concept_svg_renders_all_layers_and_boxes(vat, concept):
    """The conceptual SVG must render every layer, box, the loop, and the note."""
    assert vat.check_concept_svg(concept, CONCEPT_SVG) == []
