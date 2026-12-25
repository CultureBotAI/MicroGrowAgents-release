"""
Skill: Analyze Reasoning Trace

Reads the DBTL provenance manifests back out as a REASONING trace: per round, the
generative reasoning steps (interpretation / recommendation / human judgement,
with their model attribution and human review) and the interpretive claims with
their SUPPORTED / REFUTED / CONTESTED / SUPERSEDED verdicts, evidence, and
falsification tests; across rounds, where the loop revised an earlier conclusion.

Use it to analyse the round-1 and round-2 results through the lens of the
reasoning that produced and interpreted them — which conclusions held up, which
were overturned, and how well-evidenced each was. By default the trace also spans
DBTL0 (the MP_plus design that produced ctrl_media), so it starts where the
campaign's reasoning actually started.

Outputs (when output_dir is given):
- reasoning_trace.json  — the structured trace + metrics
- reasoning_trace.md    — the human-readable narrative

Author: MicroGrowAgents Team
Date: 2026-08-12
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from microgrowagents.analysis import reasoning_trace as rt
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter


class AnalyzeReasoningTraceSkill(BaseSkill):
    """Analyse the campaign's reasoning trace from the DBTL provenance manifests.

    Example:
        >>> skill = AnalyzeReasoningTraceSkill()  # doctest: +SKIP
        >>> result = skill.execute(rounds=[0, 1, 2])  # doctest: +SKIP
        >>> result["success"]  # doctest: +SKIP
        True
        >>> result["data"]["summary"]["overall"]["n_claims"] > 0  # doctest: +SKIP
        True
    """

    def __init__(self, base_dir: Optional[Path] = None):
        super().__init__()
        self.base_dir = base_dir or Path(__file__).resolve().parents[4]

    def get_metadata(self) -> SkillMetadata:
        return SkillMetadata(
            name="analyze-reasoning-trace",
            version="1.0.0",
            description=(
                "Extract and analyse the campaign's reasoning trace from the DBTL "
                "provenance manifests: generative steps, claims with their verdicts "
                "and evidence, and cross-round revisions."
            ),
            category="analysis",
            parameters=[
                SkillParameter(
                    name="rounds",
                    type="list",
                    description=(
                        "DBTL round numbers to trace (default: [0, 1, 2] — DBTL0 is the "
                        "MP_plus design that produced ctrl_media)"
                    ),
                    required=False,
                    default=[0, 1, 2],
                ),
                SkillParameter(
                    name="manifest_dir",
                    type="str",
                    description="Directory holding round{N}_manifest.yaml (default: data/provenance)",
                    required=False,
                ),
                SkillParameter(
                    name="output_dir",
                    type="str",
                    description="If given, write reasoning_trace.{json,md} here",
                    required=False,
                ),
            ],
            examples=[
                "analyze-reasoning-trace",
                "analyze-reasoning-trace --rounds 0 1 2 --output_dir outputs/reasoning_trace",
                "analyze-reasoning-trace --rounds 1 2   # results rounds only, excluding DBTL0",
            ],
            requires_database=False,
            requires_internet=False,
            supports_parallel=True,
            workflow_stage="review",
            triggers=[
                "reasoning trace",
                "analyze reasoning",
                "claim status",
                "which claims were refuted",
            ],
            tags=["provenance", "reasoning", "claims", "dbtl"],
            # Post-release analysis capability: not exercised to produce documented
            # v1.0.0 results, so it is held back from the manuscript's validated set.
            experimental=True,
        )

    def execute(  # type: ignore[override]  # intentional skill-specific signature
        self,
        rounds: Optional[List[int]] = None,
        manifest_dir: Optional[str] = None,
        output_dir: Optional[str] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        # Default spans DBTL0 (the MP_plus design that produced ctrl_media) through
        # the two executed rounds, so the trace starts where the campaign's reasoning
        # actually started. Pass rounds=[1, 2] for the results rounds only.
        rounds = rounds if rounds is not None else [0, 1, 2]
        mdir = Path(manifest_dir) if manifest_dir else self.base_dir / "data" / "provenance"

        missing = [
            n for n in rounds if not (mdir / f"round{n}_manifest.yaml").exists()
        ]
        if missing:
            return {
                "success": False,
                "error": (
                    f"manifest(s) not found for round(s) {missing} under {mdir} — "
                    "run `just build-provenance-manifest` first (the manifests are "
                    "local-only per repo policy)."
                ),
            }

        trace = rt.build_reasoning_trace_from_dir(rounds, mdir)
        summary = rt.summarize(trace)
        doc = rt.render_json(trace, summary)
        markdown = rt.render_markdown(trace, summary)

        outputs: List[str] = []
        if output_dir:
            out = Path(output_dir)
            out.mkdir(parents=True, exist_ok=True)
            json_path = out / "reasoning_trace.json"
            md_path = out / "reasoning_trace.md"
            json_path.write_text(json.dumps(doc, indent=2) + "\n")
            md_path.write_text(markdown)
            outputs = [str(json_path), str(md_path)]

        return {
            "success": True,
            "data": {
                "summary": summary,
                "trace": doc,
                "cross_round_links": doc["cross_round_links"],
                "outputs": outputs,
            },
            "metadata": {
                "rounds": rounds,
                "manifest_dir": str(mdir),
            },
            "formatted": markdown,
        }


__all__ = ["AnalyzeReasoningTraceSkill"]
