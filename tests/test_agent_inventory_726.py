"""The generated agent inventory (#726): what each class under agents/ is, from code.

"24 agents" was a count of documentation entries. These tests pin the inventory's
contract -- every class present, no class calls a model, release status follows the
code markers, campaign use follows the record -- and that the committed files are a
fresh derivation (``--check``), so the inventory cannot drift from the code it describes.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build_agent_inventory as bai  # noqa: E402


@pytest.fixture(scope="module")
def inv() -> dict:
    return bai.build()


@pytest.fixture(scope="module")
def rows(inv) -> dict[str, dict]:
    return {r["class_name"]: r for r in inv["agents"]}


def test_every_class_under_agents_is_a_row_and_dataclasses_are_not(inv, rows):
    assert inv["summary"]["classes"] == len(rows) == 33
    assert inv["summary"]["base_agent_subclasses"] == 27
    for excluded in ("BaseAgent", "CofactorRequirement", "IngredientRecommendation", "EnsembleOptimizationResult"):
        assert excluded not in rows


def test_list_backed_result_records_are_not_agents(inv, rows):
    """#1456: EssentialityResult is a returned list plus status fields, not an agent."""
    assert "EssentialityResult" not in rows
    assert inv["summary"]["classes"] == 33


def test_rendered_inventory_uses_the_committed_campaign_record():
    """A scope-wording regeneration must not replace retained source-dependent rows."""
    committed = json.loads(bai.OUT_JSON.read_text())
    assert bai.OUT_MD.read_text() == bai.render_md(committed)
    assert "excluding dataclasses, data-only list records" in bai.OUT_MD.read_text()


def test_inventory_excludes_only_data_only_list_subclasses(tmp_path, monkeypatch):
    """Keep operational classes and mixed bases visible; inspect source without imports."""
    (tmp_path / "value_records.py").write_text(
        "raise RuntimeError('inventory must not execute agent modules')\n"
        "class StatusValues(list[str]):\n"
        "    def __init__(self, values):\n"
        "        super().__init__(values)\n"
        "        self.status = 'complete'\n\n"
        "class BareValues(list):\n"
        "    pass\n\n"
        "class ListAgent(list[str]):\n"
        "    def run(self):\n"
        "        return 1\n\n"
        "class PrivateWorker(list):\n"
        "    def _work(self):\n"
        "        return 1\n\n"
        "class AsyncWorker(list):\n"
        "    async def run(self):\n"
        "        return 1\n\n"
        "class MixedAgent(list[str], BaseAgent):\n"
        "    pass\n\n"
        "@register_agent\n"
        "class DecoratedAgent(list):\n"
        "    pass\n\n"
        "class BoundWorker(list):\n"
        "    run = lambda self: 1\n\n"
        "class MetaclassWorker(list, metaclass=AgentMeta):\n"
        "    pass\n\n"
        "class RegisteredWorker(list, registered=True):\n"
        "    pass\n\n"
        "class OrdinaryClass:\n"
        "    pass\n"
    )
    monkeypatch.setattr(bai, "AGENTS_DIR", tmp_path)
    classes = {name for name, *_rest in bai.agent_classes()}
    assert classes == {
        "ListAgent", "PrivateWorker", "AsyncWorker", "MixedAgent", "DecoratedAgent", "BoundWorker", "OrdinaryClass",
        "MetaclassWorker", "RegisteredWorker",
    }


def test_no_class_constructs_a_prompt_or_calls_a_model(inv, rows):
    """The central fact of #724/#726: the LLM in this system is the harness, not a class."""
    assert inv["summary"]["calls_model"] == 0
    assert [c for c, r in rows.items() if r["calls_model"]] == []


def test_held_back_is_a_class_flag_and_the_comment_marker_agrees(rows, inv):
    """#792: release status was keyed on a comment. Both facts are kept and must agree."""
    from microgrowagents.agents.base_agent import BaseAgent
    from microgrowagents.agents.gapmind_agent import GapMindAgent
    from microgrowagents.agents.sql_agent import SQLAgent

    assert BaseAgent.EXPERIMENTAL is False and GapMindAgent.EXPERIMENTAL is True and SQLAgent.EXPERIMENTAL is False
    assert not [w for w in inv["warnings"] if "#792" in w], "a class flag and its comment marker disagree"
    for cls, r in rows.items():
        src = (REPO_ROOT / "src" / r["module"]).read_text()
        assert (r["release_status"] == "held-back") == ("# EXPERIMENTAL" in src), cls


def test_a_flag_without_its_comment_marker_is_reported(monkeypatch):
    """The cross-check has to be able to fire, or it is decoration."""
    real = bai.agent_classes

    def _tampered():
        return [
            (c, p, b, src.replace("# EXPERIMENTAL", "# (marker removed)"), d) if c == "GapMindAgent" else (c, p, b, src, d)
            for c, p, b, src, d in real()
        ]

    monkeypatch.setattr(bai, "agent_classes", _tampered)
    assert any("GapMindAgent" in w and "#792" in w for w in bai.build()["warnings"])


def test_the_marker_is_read_per_class_not_per_module(tmp_path, monkeypatch):
    """#807: a module-wide substring marks a second class in a marked module, and counts
    prose that merely mentions the marker (this repository has both shapes)."""
    mod = tmp_path / "two_agents.py"
    mod.write_text(
        # The module docstring discusses the convention -- the shape base_agent.py now has.
        '"""Agents for the test. Held-back ones carry a # EXPERIMENTAL: comment."""\n'
        "from microgrowagents.agents.base_agent import BaseAgent\n\n"
        "# EXPERIMENTAL: held back for the test.\n"
        "class MarkedAgent(BaseAgent):\n"
        "    EXPERIMENTAL = True\n\n"
        "# An ordinary comment about something else entirely.\n"
        "class BystanderAgent(BaseAgent):\n"
        "    pass\n"
    )
    monkeypatch.setattr(bai, "AGENTS_DIR", tmp_path)
    rows = {c: (b, held) for c, _p, b, _src, held in bai.agent_classes()}
    assert rows["MarkedAgent"][1] is True and rows["BystanderAgent"][1] is False
    src = mod.read_text()
    import ast

    nodes = {n.name: n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ClassDef)}
    assert bai._marker_above(src, nodes["MarkedAgent"]) is True
    # The module MENTIONS the marker in its docstring; only the marked class carries it.
    assert "# EXPERIMENTAL" in src
    assert bai._marker_above(src, nodes["BystanderAgent"]) is False


def test_a_subclass_of_a_held_back_agent_is_held_back(tmp_path, monkeypatch):
    """#808: EXPERIMENTAL is an ordinary class attribute; a subclass inherits it at runtime,
    so the inventory must resolve it through the base chain."""
    (tmp_path / "chain.py").write_text(
        "from microgrowagents.agents.base_agent import BaseAgent\n\n"
        "class ParentAgent(BaseAgent):\n"
        "    EXPERIMENTAL = True\n\n"
        "class ChildAgent(ParentAgent):\n"
        "    pass\n\n"
        "class UnrelatedAgent(BaseAgent):\n"
        "    pass\n"
    )
    monkeypatch.setattr(bai, "AGENTS_DIR", tmp_path)
    held = {c: h for c, _p, _b, _s, h in bai.agent_classes()}
    assert held["ParentAgent"] is True and held["ChildAgent"] is True and held["UnrelatedAgent"] is False


def test_release_status_follows_the_code_markers_and_the_taxonomy(rows, inv):
    held = {c for c, r in rows.items() if r["release_status"] == "held-back"}
    assert held == {"GapMindAgent", "GrowthCodonAgent", "KGReasoningAgent", "LiteratureAgent", "ReconcileAgent"}
    assert inv["summary"]["released"] == 24  # the Figure 1 taxonomy
    not_listed = {c for c, r in rows.items() if r["release_status"] == "not-in-taxonomy"}
    assert not_listed == {"DesignRecommendationAgent", "ExperimentalInterpretationAgent", "ResearchAuditor", "SchemaReviewAgent"}
    for c in held:
        assert rows[c]["taxonomy_category"] == "not listed", c


def test_campaign_use_is_what_the_record_says_not_what_the_count_implies(inv, rows):
    """Of 33 classes the campaign record names five: three used, two failed in v13."""
    if bai.sources_absent(inv):
        pytest.skip(f"campaign record sources absent here: {bai.sources_absent(inv)}")
    # #789: the log names a component that is not a class; it is reported, not dropped.
    assert any("ExperimentalDataAnalysis" in w for w in inv["warnings"])
    assert inv["summary"]["campaign_used"] == ["AnalogyReasoningAgent", "MaxProOptBlockAgent", "SQLAgent"]
    assert inv["summary"]["campaign_failed"] == ["GapMindAgent", "LiteratureAgent"]
    assert inv["summary"]["campaign_cited_only"] == []  # #790: a text mention alone is not use
    assert inv["summary"]["campaign_none"] == 28
    assert any(u.endswith(": cited") for u in rows["AnalogyReasoningAgent"]["campaign_use"])
    assert any("act:r1_design_generation" in u for u in rows["MaxProOptBlockAgent"]["campaign_use"])
    assert any("HTTP 429" in u for u in rows["LiteratureAgent"]["campaign_use"])
    assert any("0 pathways" in u for u in rows["GapMindAgent"]["campaign_use"])


def test_every_role_override_names_a_real_class_with_a_reason_and_defaults_are_marked(rows):
    spec = yaml.safe_load(bai.ROLES_YAML.read_text())["overrides"]
    assert set(spec) <= set(rows)
    for cls, o in spec.items():
        assert o["role"] in bai.ROLE_CLASSES and o["reason"].strip(), cls
        assert rows[cls]["role_class"] == o["role"] and rows[cls]["role_source"] == "override"
    for cls, r in rows.items():
        if cls not in spec:
            assert r["role_class"] == "deterministic-tool" and r["role_source"] == "default"


def test_model_wrappers_are_the_classes_that_reach_a_solver_or_model_or_tool(rows):
    for cls in ("GEMsemblerAgent", "EnsembleOptimizationAgent"):
        assert rows[cls]["role_class"] == "model-wrapper" and "model" in rows[cls]["external"], cls
    assert "subprocess" in rows["GapMindAgent"]["external"]


def test_an_unknown_role_or_a_missing_reason_is_refused(tmp_path, monkeypatch):
    bad = tmp_path / "roles.yaml"
    bad.write_text("overrides:\n  SQLAgent:\n    role: oracle\n    reason: x\n")
    monkeypatch.setattr(bai, "ROLES_YAML", bad)
    with pytest.raises(SystemExit, match="not one of"):
        bai.role_overrides()
    bad.write_text("overrides:\n  SQLAgent:\n    role: orchestrator\n")
    with pytest.raises(SystemExit, match="no reason"):
        bai.role_overrides()


def test_a_text_mention_is_cited_and_a_script_import_is_used(monkeypatch, tmp_path):
    """#790 on synthetic manifests: prose naming a class must not make it 'used'."""
    mdir = tmp_path / "prov"
    mdir.mkdir()
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "run_x.py").write_text("from microgrowagents.agents.sql_agent import SQLAgent\n")
    import yaml as _y
    for rnd in ("round0", "round1", "round2"):
        acts = []
        if rnd == "round1":
            acts = [
                {"activity_id": "act:mention", "description": "unlike GapMindAgent this step used nothing"},
                {"activity_id": "act:script", "replay": {"command": "uv run python scripts/run_x.py"}},
            ]
        (mdir / f"{rnd}_manifest.yaml").write_text(_y.safe_dump({"activities": acts, "entities": []}))
    monkeypatch.setattr(bai, "MANIFEST_DIR", mdir)
    monkeypatch.setattr(bai, "REPO_ROOT", tmp_path)
    cited, used, warnings = bai.manifest_citations(["GapMindAgent", "SQLAgent"])
    assert cited["GapMindAgent"] == {"act:mention"} and used["GapMindAgent"] == set()
    assert used["SQLAgent"] == {"act:script (via scripts/run_x.py)"} and cited["SQLAgent"] == set()
    assert warnings == []


def test_skills_route_to_their_engine_agents_by_registry_name(rows):
    assert "query-database" in rows["SQLAgent"]["skills"]
    assert rows["ResearchAuditor"]["skills"] == ["base_skill (every skill)"]  # #791
    assert "design-maxpro-optblock" in rows["MaxProOptBlockAgent"]["skills"]
    assert set(rows["GapMindAgent"]["skills"]) >= {"analyze-gaps", "compare-gap-fba"}
    assert "design/media/optimize_growth_conditions.py" in rows["EnsembleOptimizationAgent"]["skills"]  # #1441


def test_contribution_map_rows_are_joined_and_the_unmapped_are_visible(rows):
    assert rows["SQLAgent"]["contribution_map_verdict"].startswith("INCLUDE")
    assert rows["LiteratureAgent"]["contribution_map_verdict"].startswith("HELD BACK")
    missing = sorted(c for c, r in rows.items() if r["contribution_map_verdict"] == "not in map")
    # CofactorMediaAgent is released and in the taxonomy but has no row in the map (#726 finding).
    assert missing == ["CofactorMediaAgent", "ExperimentalInterpretationAgent", "SchemaReviewAgent"]


def test_check_holds_a_clone_without_data_to_the_code_derived_columns(tmp_path, monkeypatch, capsys):
    """CI has no data/ tree (#726 CI failure): --check must still catch a code drift there
    and must not fail on campaign columns it cannot derive."""
    monkeypatch.setattr(bai, "V13_LOG", tmp_path / "absent.yaml")
    assert bai.main(["--check"]) == 0
    assert "NOT checked here" in capsys.readouterr().out
    committed = json.loads(bai.OUT_JSON.read_text())
    fresh = bai.build()
    assert bai.sources_absent(fresh) and not bai.sources_absent(committed)
    assert bai.code_derived_view(committed) == bai.code_derived_view(fresh)
    # and a code-derived drift is still caught under the same conditions
    tampered = json.loads(json.dumps(committed))
    tampered["agents"][0]["release_status"] = "tampered"
    monkeypatch.setattr(bai, "OUT_JSON", tmp_path / "inv.json")
    (tmp_path / "inv.json").write_text(json.dumps(tampered))
    monkeypatch.setattr(bai, "OUT_MD", tmp_path / "inv.md")
    (tmp_path / "inv.md").write_text("x")
    assert bai.main(["--check"]) == 1


def test_committed_inventory_is_a_fresh_derivation():
    r = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts/build_agent_inventory.py"), "--check"],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stderr + r.stdout
    committed = json.loads(bai.OUT_JSON.read_text())
    assert committed["summary"]["classes"] == 33
