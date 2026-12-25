"""The analyze-reasoning-trace skill: a thin wrapper over the reasoning_trace module."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from microgrowagents.skills.analysis.analyze_reasoning_trace import (
    AnalyzeReasoningTraceSkill,
)


def _write_manifest(path: Path, round_id: str, round_number: int) -> None:
    path.write_text(
        yaml.safe_dump(
            {
                "round_id": round_id,
                "round": {"round_id": round_id, "round_number": round_number},
                "activities": [
                    {
                        "activity_id": f"act:{round_id}_interpretation",
                        "label": "Interpret",
                        "activity_type": "INTERPRETATION",
                        "determinism": "NONDETERMINISTIC_GENERATIVE",
                        "dbtl_phase": "LEARN",
                        "generated": ["ent:report"],
                    }
                ],
                "claims": [
                    {
                        "claim_id": f"claim:{round_id}_a",
                        "claim_text": "A.",
                        "claim_type": "RESULT",
                        "status": "SUPPORTED",
                        "confidence": "HIGH",
                        "evidence": [{"description": "e"}],
                        "falsifiable": True,
                        "human_reviewed": True,
                    }
                ],
            }
        )
    )


def _write_design_manifest(path: Path) -> None:
    """DBTL0: a design round — one generative step, no claims."""
    path.write_text(
        yaml.safe_dump(
            {
                "round_id": "DBTL0",
                "round": {"round_id": "DBTL0", "round_number": 0},
                "activities": [
                    {
                        "activity_id": "act:r0_mp_plus_design",
                        "label": "MP_plus design",
                        "activity_type": "DESIGN_GENERATION",
                        "determinism": "NONDETERMINISTIC_GENERATIVE",
                        "dbtl_phase": "DESIGN",
                        "generated": ["ent:ctrl_media_recipe"],
                    }
                ],
                "claims": [],
            }
        )
    )


@pytest.fixture()
def manifest_dir(tmp_path: Path) -> Path:
    _write_design_manifest(tmp_path / "round0_manifest.yaml")
    _write_manifest(tmp_path / "round1_manifest.yaml", "DBTL1", 1)
    _write_manifest(tmp_path / "round2_manifest.yaml", "DBTL2", 2)
    return tmp_path


def test_metadata_is_release_shaped():
    md = AnalyzeReasoningTraceSkill().get_metadata()
    assert md.name == "analyze-reasoning-trace"
    assert md.category.startswith("analysis")
    assert md.requires_database is False  # reads manifests, not the DuckDB
    assert md.experimental is True  # post-release analysis capability
    assert md.parameters  # declares rounds / manifest_dir / output_dir
    rounds_param = next(p for p in md.parameters if p.name == "rounds")
    assert rounds_param.default == [0, 1, 2]  # DBTL0 included by default


def test_execute_builds_a_trace_and_summary(manifest_dir):
    skill = AnalyzeReasoningTraceSkill()
    result = skill.execute(rounds=[1, 2], manifest_dir=str(manifest_dir))
    assert result["success"] is True
    data = result["data"]
    assert data["summary"]["overall"]["n_claims"] == 2
    assert data["summary"]["overall"]["n_generative_steps"] == 2
    assert "DBTL reasoning trace" in result["formatted"]


def test_default_rounds_include_dbtl0(manifest_dir):
    """No explicit rounds → DBTL0 design reasoning is at the head of the trace."""
    skill = AnalyzeReasoningTraceSkill()
    result = skill.execute(manifest_dir=str(manifest_dir))
    assert result["success"] is True
    per_round = result["data"]["summary"]["per_round"]
    assert "DBTL0" in per_round
    rounds = result["data"]["trace"]["rounds"]
    assert rounds[0]["round_id"] == "DBTL0"
    step_ids = {s["activity_id"] for s in rounds[0]["generative_steps"]}
    assert "act:r0_mp_plus_design" in step_ids
    assert rounds[0]["claims"] == []  # a design round has no interpretive claims


def test_execute_writes_outputs_when_asked(manifest_dir, tmp_path):
    out = tmp_path / "out"
    skill = AnalyzeReasoningTraceSkill()
    result = skill.execute(
        rounds=[1, 2], manifest_dir=str(manifest_dir), output_dir=str(out)
    )
    assert result["success"] is True
    files = {Path(p).name for p in result["data"]["outputs"]}
    assert "reasoning_trace.json" in files
    assert "reasoning_trace.md" in files
    assert (out / "reasoning_trace.json").exists()
    assert (out / "reasoning_trace.md").read_text().startswith("# DBTL reasoning trace")


def test_missing_manifest_fails_loudly_not_crashes(tmp_path):
    skill = AnalyzeReasoningTraceSkill()
    result = skill.execute(rounds=[1], manifest_dir=str(tmp_path / "nope"))
    assert result["success"] is False
    assert "manifest" in result["error"].lower()
