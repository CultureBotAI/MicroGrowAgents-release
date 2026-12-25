"""Analyse the campaign's REASONING, not just its numbers.

The DBTL provenance manifests already record how each round reasoned: generative
activities (interpretation, recommendation, human judgement) that carry their
model attribution and human review, and ``claims`` that carry evidence, a
falsification test, and a SUPPORTED / REFUTED / CONTESTED / SUPERSEDED verdict.
This module reads that structure back out and turns it into a reasoning trace —
per round, the generative steps and the claims with their outcomes; across
rounds, which conclusions were later overturned. It answers "did the loop learn,
and which of its reasoning held up?" from the record rather than from memory.

Pure functions over already-built manifests: no database, no network. The skill
``analyze-reasoning-trace`` wraps it for CLI/agent use.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import yaml

#: The determinism classes that carry REASONING — a language model's generation
#: or a human's judgement. Deterministic/computational steps transform data but
#: do not reason, so they are not part of the reasoning trace.
REASONING_DETERMINISM = frozenset({"NONDETERMINISTIC_GENERATIVE", "HUMAN_JUDGEMENT"})

#: A verdict counts toward the refutation rate only once the claim reached one.
#: SUPERSEDED means "replaced by a better-scoped claim", not "the reasoning was
#: wrong", so it is excluded from the denominator.
_VERDICT_STATUSES = frozenset({"SUPPORTED", "REFUTED", "CONTESTED"})


@dataclass(frozen=True)
class Evidence:
    description: str
    entity_ref: Optional[str]
    evidence_strength: Optional[str]


@dataclass(frozen=True)
class ClaimTrace:
    claim_id: str
    round_id: str
    claim_text: str
    claim_type: Optional[str]
    status: Optional[str]
    confidence: Optional[str]
    asserted_by: Optional[str]
    derived_from_activities: tuple[str, ...]
    evidence: tuple[Evidence, ...]
    n_expert_priors: int
    falsifiable: Optional[bool]
    falsification_test: Optional[str]
    refuted_by_activity: Optional[str]
    refutation_note: Optional[str]
    supersedes: Optional[str]
    superseded_by: Optional[str]
    reporting_decision: Optional[str]
    human_reviewed: Optional[bool]


@dataclass(frozen=True)
class GenerativeStep:
    activity_id: str
    round_id: str
    label: str
    activity_type: str
    determinism: str
    dbtl_phase: Optional[str]
    used: tuple[str, ...]
    generated: tuple[str, ...]
    model_id: Optional[str]
    model_confidence: Optional[str]
    human_review_decision: Optional[str]
    rationale: Optional[str]


@dataclass(frozen=True)
class RoundTrace:
    round_id: str
    round_number: Optional[int]
    generative_steps: tuple[GenerativeStep, ...]
    claims: tuple[ClaimTrace, ...]


@dataclass(frozen=True)
class ReasoningTrace:
    rounds: tuple[RoundTrace, ...]


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load_manifest(path: Path) -> dict:
    """Load one round manifest from disk."""
    return yaml.safe_load(Path(path).read_text())


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------

def _model_attribution(activity: dict) -> tuple[Optional[str], Optional[str]]:
    inferred = (
        (activity.get("nondeterminism") or {})
        .get("llm_invocation", {})
        .get("inferred_model", {})
    )
    return inferred.get("model_id"), inferred.get("confidence")


def _human_review_decision(activity: dict) -> Optional[str]:
    nd = activity.get("nondeterminism") or {}
    review = nd.get("llm_invocation", {}).get("human_review") or nd.get("human_decision")
    if isinstance(review, dict):
        return review.get("decision")
    return None


def extract_generative_steps(manifest: dict) -> list[GenerativeStep]:
    """Reasoning steps: activities whose determinism is a reasoning class."""
    round_id = manifest.get("round_id", "?")
    steps: list[GenerativeStep] = []
    for act in manifest.get("activities") or []:
        if act.get("determinism") not in REASONING_DETERMINISM:
            continue
        model_id, model_conf = _model_attribution(act)
        steps.append(
            GenerativeStep(
                activity_id=act.get("activity_id", "?"),
                round_id=round_id,
                label=act.get("label", ""),
                activity_type=act.get("activity_type", "?"),
                determinism=act.get("determinism", "?"),
                dbtl_phase=act.get("dbtl_phase"),
                used=tuple(act.get("used") or ()),
                generated=tuple(act.get("generated") or ()),
                model_id=model_id,
                model_confidence=model_conf,
                human_review_decision=_human_review_decision(act),
                rationale=act.get("description"),
            )
        )
    return steps


def _evidence(items: Any) -> tuple[Evidence, ...]:
    out = []
    for e in items or []:
        out.append(
            Evidence(
                description=e.get("description", ""),
                entity_ref=e.get("entity_ref"),
                evidence_strength=e.get("evidence_strength"),
            )
        )
    return tuple(out)


def extract_claims(manifest: dict) -> list[ClaimTrace]:
    """Every interpretive claim, with its verdict, evidence and falsifier."""
    round_id = manifest.get("round_id", "?")
    claims: list[ClaimTrace] = []
    for c in manifest.get("claims") or []:
        claims.append(
            ClaimTrace(
                claim_id=c.get("claim_id", "?"),
                round_id=round_id,
                claim_text=c.get("claim_text", ""),
                claim_type=c.get("claim_type"),
                status=c.get("status"),
                confidence=c.get("confidence"),
                asserted_by=c.get("asserted_by"),
                derived_from_activities=tuple(c.get("derived_from_activities") or ()),
                evidence=_evidence(c.get("evidence")),
                n_expert_priors=len(c.get("expert_priors") or ()),
                falsifiable=c.get("falsifiable"),
                falsification_test=c.get("falsification_test"),
                refuted_by_activity=c.get("refuted_by_activity"),
                refutation_note=c.get("refutation_note"),
                supersedes=c.get("supersedes"),
                superseded_by=c.get("superseded_by"),
                reporting_decision=c.get("reporting_decision"),
                human_reviewed=c.get("human_reviewed"),
            )
        )
    return claims


def build_round_trace(manifest: dict) -> RoundTrace:
    return RoundTrace(
        round_id=manifest.get("round_id", "?"),
        round_number=(manifest.get("round") or {}).get("round_number"),
        generative_steps=tuple(extract_generative_steps(manifest)),
        claims=tuple(extract_claims(manifest)),
    )


def build_reasoning_trace(manifests: list[dict]) -> ReasoningTrace:
    return ReasoningTrace(rounds=tuple(build_round_trace(m) for m in manifests))


def build_reasoning_trace_from_dir(
    rounds: list[int], manifest_dir: Path
) -> ReasoningTrace:
    """Load ``round{N}_manifest.yaml`` for each N and build the trace."""
    manifests = [
        load_manifest(Path(manifest_dir) / f"round{n}_manifest.yaml") for n in rounds
    ]
    return build_reasoning_trace(manifests)


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

def _round_metrics(claims: tuple[ClaimTrace, ...], steps: tuple[GenerativeStep, ...]) -> dict:
    status_counts: dict[str, int] = {}
    for c in claims:
        status_counts[c.status or "UNSTATED"] = status_counts.get(c.status or "UNSTATED", 0) + 1
    verdicts = [c for c in claims if c.status in _VERDICT_STATUSES]
    refuted = sum(1 for c in claims if c.status == "REFUTED")
    n_evidence = sum(len(c.evidence) for c in claims)
    n_falsifiable = sum(1 for c in claims if c.falsifiable)
    n_reviewed = sum(1 for c in claims if c.human_reviewed)
    n_model = sum(1 for s in steps if s.model_id)
    n = len(claims) or 1
    return {
        "n_claims": len(claims),
        "status_counts": status_counts,
        "refuted": refuted,
        "refutation_rate": round(refuted / len(verdicts), 4) if verdicts else 0.0,
        "evidence_density": round(n_evidence / n, 4),
        "falsifiable_fraction": round(n_falsifiable / n, 4),
        "human_review_coverage": round(n_reviewed / n, 4),
        "n_generative_steps": len(steps),
        "model_attribution_coverage": round(n_model / (len(steps) or 1), 4),
    }


def summarize(trace: ReasoningTrace) -> dict:
    """Per-round and overall reasoning metrics."""
    per_round = {
        r.round_id: _round_metrics(r.claims, r.generative_steps) for r in trace.rounds
    }
    all_claims = tuple(c for r in trace.rounds for c in r.claims)
    all_steps = tuple(s for r in trace.rounds for s in r.generative_steps)
    return {"per_round": per_round, "overall": _round_metrics(all_claims, all_steps)}


def cross_round_links(trace: ReasoningTrace) -> list[dict]:
    """Supersession / refutation links between claims in different rounds.

    A round-N claim whose ``supersedes`` (or ``superseded_by``) names a claim in
    a different round is where the loop revised an earlier conclusion — the
    clearest signal of learning across rounds.
    """
    round_of = {c.claim_id: c.round_id for r in trace.rounds for c in r.claims}
    links: list[dict] = []
    seen: set[tuple[str, str, str]] = set()

    def add(kind: str, frm: str, to: Optional[str]) -> None:
        if not to or to not in round_of:
            return
        if round_of.get(frm) == round_of.get(to):
            return  # same-round revision is not a cross-round link
        key = (kind, frm, to)
        if key not in seen:
            seen.add(key)
            links.append({"kind": kind, "from_claim": frm, "to_claim": to})

    for r in trace.rounds:
        for c in r.claims:
            add("SUPERSEDES", c.claim_id, c.supersedes)
            # Express superseded_by from the successor's side so the arrow always
            # points newer -> older, however the record stored it.
            if c.superseded_by:
                add("SUPERSEDES", c.superseded_by, c.claim_id)
    return links


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def render_json(trace: ReasoningTrace, summary: dict) -> dict:
    def claim_doc(c: ClaimTrace) -> dict:
        return {
            "claim_id": c.claim_id,
            "claim_text": c.claim_text,
            "claim_type": c.claim_type,
            "status": c.status,
            "confidence": c.confidence,
            "asserted_by": c.asserted_by,
            "n_evidence": len(c.evidence),
            "n_expert_priors": c.n_expert_priors,
            "falsifiable": c.falsifiable,
            "falsification_test": c.falsification_test,
            "refuted_by_activity": c.refuted_by_activity,
            "refutation_note": c.refutation_note,
            "supersedes": c.supersedes,
            "superseded_by": c.superseded_by,
            "reporting_decision": c.reporting_decision,
            "human_reviewed": c.human_reviewed,
        }

    def step_doc(s: GenerativeStep) -> dict:
        return {
            "activity_id": s.activity_id,
            "label": s.label,
            "activity_type": s.activity_type,
            "determinism": s.determinism,
            "dbtl_phase": s.dbtl_phase,
            "used": list(s.used),
            "generated": list(s.generated),
            "model_id": s.model_id,
            "model_confidence": s.model_confidence,
            "human_review_decision": s.human_review_decision,
        }

    return {
        "rounds": [
            {
                "round_id": r.round_id,
                "round_number": r.round_number,
                "generative_steps": [step_doc(s) for s in r.generative_steps],
                "claims": [claim_doc(c) for c in r.claims],
            }
            for r in trace.rounds
        ],
        "cross_round_links": cross_round_links(trace),
        "summary": summary,
    }


_PHASE_ORDER = {"DESIGN": 0, "BUILD": 1, "TEST": 2, "LEARN": 3}


def render_markdown(trace: ReasoningTrace, summary: dict) -> str:
    lines: list[str] = ["# DBTL reasoning trace", ""]
    ov = summary["overall"]
    lines += [
        "## Overall",
        "",
        f"- Reasoning steps (generative/judgement): **{ov['n_generative_steps']}** "
        f"(model-attributed {ov['model_attribution_coverage']:.0%})",
        f"- Claims: **{ov['n_claims']}** — "
        + ", ".join(f"{k} {v}" for k, v in sorted(ov["status_counts"].items())),
        f"- Refutation rate (of claims that reached a verdict): **{ov['refutation_rate']:.0%}** "
        f"({ov['refuted']} refuted)",
        f"- Evidence density: **{ov['evidence_density']}** items/claim · "
        f"falsifiable **{ov['falsifiable_fraction']:.0%}** · "
        f"human-reviewed **{ov['human_review_coverage']:.0%}**",
        "",
    ]

    links = cross_round_links(trace)
    if links:
        lines += ["## Where the loop revised itself (cross-round)", ""]
        for link in links:
            lines.append(f"- `{link['from_claim']}` **{link['kind']}** `{link['to_claim']}`")
        lines.append("")

    for r in trace.rounds:
        lines += [f"## {r.round_id}" + (f" (round {r.round_number})" if r.round_number is not None else ""), ""]
        steps = sorted(
            r.generative_steps, key=lambda s: _PHASE_ORDER.get(s.dbtl_phase or "", 9)
        )
        if steps:
            lines += ["### Reasoning steps", ""]
            for s in steps:
                model = f" — model {s.model_id} ({s.model_confidence})" if s.model_id else ""
                review = f", review {s.human_review_decision}" if s.human_review_decision else ""
                lines.append(
                    f"- `{s.activity_id}` [{s.dbtl_phase or '?'}, {s.activity_type}]{model}{review}"
                )
                if s.rationale:
                    lines.append(f"  - {s.rationale}")
            lines.append("")
        if r.claims:
            lines += ["### Claims", ""]
            for c in r.claims:
                mark = {
                    "SUPPORTED": "✅",
                    "REFUTED": "❌",
                    "CONTESTED": "⚠️",
                    "SUPERSEDED": "↻",
                }.get(c.status or "", "•")
                lines.append(
                    f"- {mark} **{c.status or 'UNSTATED'}** `{c.claim_id}` "
                    f"({c.claim_type or '?'}, {c.confidence or '?'}) — "
                    f"{len(c.evidence)} evidence, "
                    f"{c.n_expert_priors} expert prior(s)"
                )
                text = (c.claim_text or "").strip().replace("\n", " ")
                if text:
                    lines.append(f"  - {text[:240]}")
                if c.status == "REFUTED" and c.refutation_note:
                    lines.append(
                        f"  - refuted by `{c.refuted_by_activity}`: "
                        f"{c.refutation_note.strip().replace(chr(10), ' ')[:200]}"
                    )
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"
