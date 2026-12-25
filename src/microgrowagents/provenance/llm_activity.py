"""Audit prospective LLM decisions by concordance, without rerunning a model (#727)."""

from __future__ import annotations

import itertools
import json
import math
import re
import statistics
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from microgrowagents.analysis.agentic_evidence import digest
from microgrowagents.analysis.agentic_evaluation import canonical_factor, jaccard


def attach_llm_activity_specs(manifest: dict[str, Any], registration: Path) -> None:
    """Attach deposited prospective accounts without changing historical classification."""
    if not registration.exists():
        return
    specs = json.loads(registration.read_text())["activities"]
    for activity in manifest["activities"]:
        if activity["activity_id"] in specs:
            if activity["determinism"] != "NONDETERMINISTIC_GENERATIVE":
                raise ValueError("LLMActivitySpec requires a generative boundary activity")
            activity["llm_activity"] = specs[activity["activity_id"]]


@dataclass(frozen=True)
class LLMActivitySpec:
    """Inputs for a decision-concordance audit of frozen prospective run records."""

    run_register: str
    comparison_reference: str
    models: tuple[str, ...]
    minimum_runs_per_model: int = 5
    comparison_method: str = "DECISION_CONCORDANCE"
    reference_sha256: str | None = None

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> LLMActivitySpec:
        """Read the corresponding LinkML slot without treating it as deterministic replay."""
        return cls(
            run_register=value["run_register"],
            comparison_reference=value["comparison_reference"],
            models=tuple(value["models"]),
            minimum_runs_per_model=value.get("minimum_runs_per_model", 5),
            comparison_method=value.get("comparison_method", "DECISION_CONCORDANCE"),
            reference_sha256=value.get("reference_sha256"),
        )


def _path(root: Path, value: str) -> Path:
    path = root / value
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("concordance artifact resolves outside the declared root")
    return path


def decision_matches(observed: Any, reference: Mapping[str, Any]) -> bool:
    """Compare a decision using a predeclared identity rule and numeric tolerance."""
    expected = reference["expected"]
    kind = reference.get("kind", "exact")
    if kind in {"set", "chemical_set"}:
        if not isinstance(observed, list) or not all(isinstance(v, str) for v in observed):
            return False
        normalize = (
            canonical_factor if kind == "chemical_set" else lambda value: value.strip().casefold()
        )
        return {normalize(x) for x in observed} == {normalize(x) for x in expected}
    if kind == "number":
        return (
            isinstance(observed, (int, float))
            and not isinstance(observed, bool)
            and math.isfinite(observed)
            and math.isclose(
                observed,
                expected,
                rel_tol=reference.get("relative_tolerance", 0),
                abs_tol=reference.get("absolute_tolerance", 0),
            )
        )
    if kind == "numbers":
        return (
            isinstance(observed, list)
            and len(observed) == len(expected)
            and all(
                decision_matches(x, {**reference, "kind": "number", "expected": y})
                for x, y in zip(observed, expected)
            )
        )
    if kind != "exact":
        raise ValueError(f"unknown decision comparison kind: {kind}")
    if isinstance(expected, bool) or isinstance(observed, bool):
        return type(observed) is type(expected) and observed == expected
    return observed == expected


def verify_concordance(spec: LLMActivitySpec, root: Path) -> dict[str, Any]:
    """Recompute per-decision concordance and stability from checksum-verified records.

    MEASURED means the deposited account is complete and internally consistent.
    The concordance fraction can still be zero: disagreement is a measured result.
    """
    if (
        spec.comparison_method != "DECISION_CONCORDANCE"
        or spec.minimum_runs_per_model < 5
        or not spec.models
        or len(set(spec.models)) != len(spec.models)
        or not re.fullmatch(r"[a-f0-9]{64}", spec.reference_sha256 or "")
    ):
        raise ValueError("invalid LLMActivitySpec")
    reference_path = _path(root, spec.comparison_reference)
    register_path = _path(root, spec.run_register)
    if not reference_path.exists() or not register_path.exists():
        return {
            "status": "INCOMPLETE",
            "problems": ["reference or run register is absent"],
            "models": {},
        }
    if spec.reference_sha256 and digest(reference_path) != spec.reference_sha256:
        return {
            "status": "FAILED",
            "problems": ["comparison reference checksum mismatch"],
            "models": {},
        }
    reference = json.loads(reference_path.read_text())["decisions"]
    records = json.loads(register_path.read_text())["runs"]
    problems = []
    groups: dict[str, list[dict[str, Any]]] = {model: [] for model in spec.models}
    seen = set()
    seen_trials = set()
    for run in records:
        if run["run_id"] in seen:
            problems.append("duplicate run id: " + run["run_id"])
        seen.add(run["run_id"])
        if run.get("status") != "VALID":
            continue
        if run.get("trial_key"):
            if run["trial_key"] in seen_trials:
                problems.append("duplicate valid trial: " + run["trial_key"])
            seen_trials.add(run["trial_key"])
        if run["model"] not in groups:
            problems.append("unregistered model in valid run: " + run["run_id"])
            continue
        artifacts = run.get("artifacts", {})
        required = [run["decisions_path"], run["model_calls_path"]]
        if any(name not in artifacts for name in required):
            problems.append("unhashed decision or model-call artifact: " + run["run_id"])
            continue
        intact = True
        for name, expected in artifacts.items():
            path = _path(root, name)
            if not path.is_file() or digest(path) != expected:
                problems.append("artifact checksum mismatch: " + name)
                intact = False
        if not intact:
            continue
        decisions = json.loads(_path(root, run["decisions_path"]).read_text())
        calls = [
            json.loads(line)
            for line in _path(root, run["model_calls_path"]).read_text().splitlines()
            if line.strip()
        ]
        real = [call for call in calls if call.get("model") and call["model"] != "<synthetic>"]
        if not real or {call["model"] for call in real} != {run["model"]}:
            problems.append("missing or unpinned model identity: " + run["run_id"])
            continue
        groups[run["model"]].append(
            {
                "decisions": decisions,
                "tools": {name for call in real for name in call.get("tool_use", [])},
            }
        )
    models: dict[str, Any] = {}
    for model, runs in groups.items():
        table = {}
        for key, expected in reference.items():
            observations = [run["decisions"].get(expected.get("observed_key", key)) for run in runs]
            matches = sum(decision_matches(value, expected) for value in observations)
            present = [value for value in observations if value is not None]
            pairs = list(itertools.combinations(present, 2))
            agreements = [
                jaccard(a, b)
                if expected.get("kind") == "chemical_set"
                and isinstance(a, list)
                and isinstance(b, list)
                else float(decision_matches(a, {**expected, "expected": b}))
                for a, b in pairs
            ]
            table[key] = {
                "concordance": matches / len(runs) if runs else None,
                "matches": matches,
                "n_runs": len(runs),
                "missing": len(runs) - len(present),
                "stability": statistics.mean(agreements) if agreements else None,
            }
        tools = Counter(name for run in runs for name in run["tools"])
        models[model] = {
            "n_valid_runs": len(runs),
            "decisions": table,
            "runs_reaching_tool": dict(sorted(tools.items())),
        }
    status = (
        "FAILED"
        if problems
        else "MEASURED"
        if all(len(runs) >= spec.minimum_runs_per_model for runs in groups.values())
        else "INCOMPLETE"
    )
    return {
        "status": status,
        "comparison_method": "DECISION_CONCORDANCE",
        "models": models,
        "problems": problems,
    }
