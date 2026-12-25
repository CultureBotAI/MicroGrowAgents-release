"""
Tests for ExperimentalInterpretationAgent and InterpretExperimentalResultsSkill.

Tests the agent and skill for generating evidence-based interpretation reports
from experimental growth data.

.. important::

   Every test that *executes* the skill or agent must pass ``output_dir=tmp_path``.
   Both default their output directory to the discovered ``analysis_dir``, which is a
   live directory under ``outputs/``. Without the override these tests overwrite
   ``INTERPRETATION_REPORT.md`` and ``INTERPRETATION_EVIDENCE.md`` in place.

   Those two files are LLM-generated boundary artifacts: the provenance model
   requires them to stay frozen under a recorded SHA256 so everything downstream of
   them remains replayable. Regenerating them breaks the freeze and drifts the
   manifest, which showed up as ``test_in_repo_entity_checksums_match_disk[round1]``
   and ``test_local_manifests_are_not_stale`` failing after any full test run.
"""

import pytest
from pathlib import Path

from microgrowagents.agents.analysis.experimental_interpretation_agent import (
    ExperimentalInterpretationAgent,
    run_interpretation,
)
from microgrowagents.skills.analysis.experimental.interpret_experimental_results import (
    InterpretExperimentalResultsSkill,
)


@pytest.fixture
def v10_analysis_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Supply real statistics without depending on installed outputs (#1107)."""
    monkeypatch.chdir(tmp_path)
    analysis_dir = tmp_path / "outputs" / "fixture_v10_experimental_analysis"
    analysis_dir.mkdir(parents=True)
    (analysis_dir / "control_statistics.tsv").write_text(
        "\tmean\tstd\tn\nOD600_t1\t0.1\t0.01\t3\n", encoding="utf-8"
    )
    (analysis_dir / "replicate_statistics.tsv").write_text(
        "Condition_ID\tmax_OD600_norm\tTotal_Phosphate_mM_first\t"
        "(NH4)2SO4_mM_first\tSuccinate_mM_first\tMethanol_mM_first\n"
        "fixture-low\t0.2\t1\t2\t3\t4\n"
        "fixture-high\t0.8\t5\t6\t7\t8\n",
        encoding="utf-8",
    )
    return analysis_dir


@pytest.fixture
def v10_clustering_dir(v10_analysis_dir: Path) -> Path:
    """Exercise the real clustering parser with two small synthetic clusters."""
    clustering_dir = v10_analysis_dir.with_name(
        "fixture_v10_experimental_analysis_clustering"
    )
    clustering_dir.mkdir()
    (clustering_dir / "cluster_descriptions_growth.txt").write_text(
        "Cluster 1\nSynthetic fixture group one.\n"
        "Cluster 2\nSynthetic fixture group two.\n",
        encoding="utf-8",
    )
    return clustering_dir


class TestInterpretExperimentalResultsSkill:
    """Tests for InterpretExperimentalResultsSkill."""

    def test_skill_metadata(self):
        """Test skill metadata is properly defined."""
        skill = InterpretExperimentalResultsSkill()
        metadata = skill.get_metadata()

        assert metadata.name == "interpret-experimental-results"
        assert metadata.category == "analysis/experimental"
        assert metadata.workflow_stage == "review"
        assert metadata.supports_parallel is True
        assert "analyze-od600" in metadata.dependencies
        assert len(metadata.triggers) > 0

    def test_skill_execute_auto_discovery(self, v10_analysis_dir, v10_clustering_dir, tmp_path):
        """Test skill execution with auto-discovery."""
        skill = InterpretExperimentalResultsSkill()
        result = skill.execute(
            source_version="v10", include_literature=False, output_dir=tmp_path
        )

        # Check result structure
        assert "interpretation_report" in result
        assert "evidence_report" in result
        assert "citation_report" in result
        assert "summary" in result
        assert "metadata" in result

        # Check summary
        summary = result["summary"]
        assert summary["n_conditions"] > 0
        assert summary["boundary_effects"] >= 0
        assert summary["n_conditions"] == 2
        assert summary["n_clusters"] == 2
        assert Path(result["metadata"]["analysis_dir"]) == v10_analysis_dir
        assert Path(result["metadata"]["clustering_dir"]) == v10_clustering_dir

        # Check files exist
        assert Path(result["interpretation_report"]).exists()
        assert Path(result["evidence_report"]).exists()
        assert Path(result["citation_report"]).exists()

    def test_skill_execute_direct_path(self, v10_analysis_dir, v10_clustering_dir, tmp_path):
        """Test skill execution with direct paths."""
        skill = InterpretExperimentalResultsSkill()
        result = skill.execute(
            analysis_dir=v10_analysis_dir,
            clustering_dir=v10_clustering_dir,
            include_literature=True,
            output_dir=tmp_path,
        )

        # Check files were generated
        assert Path(result["interpretation_report"]).exists()
        assert Path(result["evidence_report"]).exists()
        assert Path(result["citation_report"]).exists()

        # Verify literature was included
        summary = result["summary"]
        assert summary["literature_refs"] > 0
        assert summary["n_conditions"] == 2
        assert summary["n_clusters"] == 2
        assert Path(result["metadata"]["analysis_dir"]) == v10_analysis_dir
        assert Path(result["metadata"]["clustering_dir"]) == v10_clustering_dir


class TestExperimentalInterpretationAgent:
    """Tests for ExperimentalInterpretationAgent."""

    def test_agent_init(self):
        """Test agent initialization."""
        agent = ExperimentalInterpretationAgent(source_version="v10")

        assert agent.source_version == "v10"
        assert agent.organism_name == "Methylorubrum extorquens AM-1"
        assert agent.include_literature is True
        assert agent.skill is not None

    def test_agent_run(self, v10_analysis_dir, v10_clustering_dir, tmp_path):
        """Test agent execution."""
        agent = ExperimentalInterpretationAgent(source_version="v10", output_dir=tmp_path)
        result = agent.run()

        # Check result structure
        assert "interpretation_report" in result
        assert "evidence_report" in result
        assert "citation_report" in result
        assert result["summary"]["n_conditions"] == 2
        assert result["summary"]["n_clusters"] == 2
        assert agent.analysis_dir == v10_analysis_dir
        assert agent.clustering_dir == v10_clustering_dir

        # Check metadata file was created
        output_dir = agent.output_dir or agent.analysis_dir
        metadata_file = output_dir / "interpretation_metadata.json"
        assert metadata_file.exists()

    def test_run_interpretation_convenience_function(
        self, v10_analysis_dir, v10_clustering_dir, tmp_path
    ):
        """Test convenience function for running interpretation."""
        result = run_interpretation(source_version="v10", output_dir=tmp_path)

        assert "interpretation_report" in result
        assert Path(result["interpretation_report"]).exists()
        assert result["summary"]["n_conditions"] == 2
        assert result["summary"]["n_clusters"] == 2
        assert Path(result["metadata"]["analysis_dir"]) == v10_analysis_dir
        assert Path(result["metadata"]["clustering_dir"]) == v10_clustering_dir


def test_skill_registration():
    """Test that the skill can be discovered via registry."""
    from microgrowagents.skills.registry import get_global_registry

    registry = get_global_registry()

    # Check if skill is registered
    skill_class = registry.get_skill("interpret-experimental-results")
    assert skill_class is not None
    assert skill_class == InterpretExperimentalResultsSkill


class TestOverwriteGuard:
    """#465: the skill defaulted output_dir to the LIVE analysis_dir, so any
    invocation without an explicit dir silently overwrote LLM-authored frozen
    prose — it happened 2026-07-26 and again 2026-08-10 (fa06084 fixed only
    the four test call sites, not the footgun). A defaulted target with
    existing interpretation files must refuse unless overwrite=True."""

    def _analysis_dir_with_existing_report(self, tmp_path):
        d = tmp_path / "analysis"
        d.mkdir()
        (d / "INTERPRETATION_REPORT.md").write_text("FROZEN PROSE — do not clobber\n")
        return d

    def test_defaulted_output_dir_refuses_to_overwrite(self, tmp_path):
        from microgrowagents.skills.analysis.experimental.interpret_experimental_results import (
            InterpretExperimentalResultsSkill,
        )

        d = self._analysis_dir_with_existing_report(tmp_path)
        skill = InterpretExperimentalResultsSkill()
        with pytest.raises(FileExistsError, match="overwrite=True"):
            skill.execute(analysis_dir=d)
        assert (d / "INTERPRETATION_REPORT.md").read_text().startswith("FROZEN PROSE"), \
            "the guard must fire BEFORE any file is written"

    def test_explicit_output_dir_elsewhere_is_untouched_by_the_guard(self, tmp_path):
        """An explicit output_dir is a deliberate choice — the guard only
        polices the DEFAULTED live-directory case. (The run may still fail
        later on missing analysis inputs; only the guard's behavior is
        under test, so any non-FileExistsError outcome passes.)"""
        from microgrowagents.skills.analysis.experimental.interpret_experimental_results import (
            InterpretExperimentalResultsSkill,
        )

        d = self._analysis_dir_with_existing_report(tmp_path)
        out = tmp_path / "elsewhere"
        out.mkdir()
        skill = InterpretExperimentalResultsSkill()
        try:
            skill.execute(analysis_dir=d, output_dir=out)
        except FileExistsError:
            pytest.fail("guard fired on an explicit output_dir")
        except Exception:
            pass

    def test_overwrite_true_bypasses_the_guard(self, tmp_path):
        from microgrowagents.skills.analysis.experimental.interpret_experimental_results import (
            InterpretExperimentalResultsSkill,
        )

        d = self._analysis_dir_with_existing_report(tmp_path)
        skill = InterpretExperimentalResultsSkill()
        try:
            skill.execute(analysis_dir=d, overwrite=True)
        except FileExistsError:
            pytest.fail("overwrite=True must bypass the guard")
        except Exception:
            pass
