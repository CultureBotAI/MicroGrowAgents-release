"""Reproducible generic design using the existing MaxPro numerical engine."""

from __future__ import annotations

import hashlib
import json
import math
import tempfile
from importlib.metadata import version
from pathlib import Path
from typing import Any

from microgrowagents.projects.context import ProjectContext, write_json
from microgrowagents.projects.evidence import local_path
from microgrowagents.projects.models import ProjectError, identifier
from microgrowagents.utils.checksums import compute_paths_checksums


def _positive_int(value: int, name: str, minimum: int = 1) -> int:
    if type(value) is not int or value < minimum:
        raise ProjectError(f"{name} must be an integer >= {minimum}")
    return value


def execution_metadata() -> dict[str, Any]:
    """Capture engine source bytes and installed numerical dependency versions."""
    package = Path(__file__).resolve().parents[1]
    sources = compute_paths_checksums(
        ["projects/*.py", "utils/maxpro_optblock.py", "provenance/tracker.py"], root=package,
    )
    return {
        "implementation_sha256": sources["combined_sha256"],
        "source_files": sources["checksums"],
        "versions": {name: version(name) for name in ("microgrowagents", "numpy", "scipy", "pandas", "duckdb")},
    }


def design_project(
    context: ProjectContext,
    *,
    n_samples: int,
    seed: int,
    run_id: str,
    candidate_count: int | None = None,
    max_iterations: int = 20,
    candidate_method: str = "lhs",
    replicates: int = 1,
    block_size: int | None = None,
    blank_controls: int = 0,
) -> Path:
    """Generate a checked design, candidate membership, complete recipes and sample plan.

    MaxPro operates on dimensionless [0, 1] factors. The archive retains native
    final-concentration units and includes fixed ingredients. Blocking here is
    a randomized execution layout, not a claim of block-optimal design.
    """
    context._verify_inputs()
    report = context.recommend()
    if not report["success"]:
        raise ProjectError("Cannot generate design without admissible bounds: " + "; ".join(report["blockers"]))
    identifier(run_id, "run_id")
    n_samples = _positive_int(n_samples, "n_samples", 2)
    candidate_count = _positive_int(candidate_count if candidate_count is not None else n_samples * 20,
                                    "candidate_count", n_samples)
    _positive_int(max_iterations, "max_iterations")
    _positive_int(replicates, "replicates")
    _positive_int(blank_controls, "blank_controls", 0)
    _positive_int(seed, "seed", 0)
    block_size = _positive_int(block_size if block_size is not None else n_samples * replicates + blank_controls,
                               "block_size", blank_controls + 1)
    if candidate_method not in {"lhs", "sobol", "random"}:
        raise ProjectError("candidate_method must be lhs, sobol or random")
    destination = context.output_dir / run_id
    if destination.exists():
        raise ProjectError(f"Design output already exists: {destination}")

    # Heavy numerical imports are confined to the enabled design capability.
    from microgrowagents._optional import import_optional
    import_optional("scipy", extra="analysis")
    import numpy as np
    import pandas as pd

    from microgrowagents.provenance.tracker import ProvenanceTracker
    from microgrowagents.utils.maxpro_optblock import CandidateSetGenerator, ExchangeOptimizer, MaxProCriterion

    variables = [c for c in context.medium.components if not c.fixed]
    factors = [dict(id=c.id, name=c.name, unit=c.unit, **r["bounds"])
               for c, r in zip(context.medium.components, report["components"]) if not c.fixed]
    generator = CandidateSetGenerator()
    method = getattr(generator, "generate_" + candidate_method)
    normalized = (np.random.default_rng(seed).random((candidate_count, len(variables)))
                  if candidate_method == "random" else
                  method(candidate_count, len(variables), [(0.0, 1.0)] * len(variables), seed=seed))
    lower = np.array([factor["min"] for factor in factors])
    upper = np.array([factor["max"] for factor in factors])
    actual = lower + normalized * (upper - lower)
    admitted = np.ones(len(normalized), dtype=bool)
    constraints_path = context.root / "inputs/constraints.yaml"
    if constraints_path.is_file():
        from microgrowagents.projects.constraints import admissible_candidates
        admitted = admissible_candidates(constraints_path, context.medium, actual)
    if int(admitted.sum()) < n_samples:
        raise ProjectError(f"Insufficient admissible candidates: {int(admitted.sum())} < {n_samples}")
    indices = np.flatnonzero(admitted)
    available = normalized[indices]
    rng = np.random.default_rng(seed)
    initial = available[rng.choice(len(available), size=n_samples, replace=False)]
    request = {
        "n_samples": n_samples, "seed": seed, "candidate_count": candidate_count,
        "actual_candidate_count": len(normalized), "candidate_method": candidate_method,
        "max_iterations": max_iterations, "replicates": replicates, "block_size": block_size,
        "blank_controls": blank_controls,
    }
    tracker = ProvenanceTracker(context.db_path, context.provenance_dir)
    session = tracker.start_session("ProjectDesign", "generic numeric design",
                                    {**request, "input_sha256": context.input_sha256})
    finalized = False
    try:
        optimized = ExchangeOptimizer(MaxProCriterion()).optimize(
            candidates=available, initial_design=initial, max_iterations=max_iterations,
            candidate_sample_size=None,
        )
        selected = []
        for point in optimized["design"]:
            matches = np.flatnonzero(np.all(normalized == point, axis=1))
            if len(matches) != 1 or not admitted[matches[0]]:
                raise ProjectError("Optimized point has no unique admissible candidate identity")
            selected.append(int(matches[0]))
        if len(set(selected)) != n_samples or not math.isfinite(float(optimized["criterion_value"])):
            raise ProjectError("Design has duplicate candidates or a nonfinite quality criterion")
        candidate_ids = [f"candidate_{index + 1:06d}" for index in range(len(normalized))]
        candidates = pd.DataFrame(actual, columns=[c.id for c in variables])
        candidates.insert(0, "candidate_id", candidate_ids)
        candidates["admissible"] = admitted
        design = candidates.iloc[selected].drop(columns="admissible").copy()
        condition_ids = [f"condition_{index + 1:04d}" for index in range(n_samples)]
        design.insert(0, "condition_id", condition_ids)
        recipes = []
        for row_index, condition in enumerate(condition_ids):
            concentrations = dict(zip([c.id for c in variables], actual[selected[row_index]]))
            for component in context.medium.components:
                recipes.append({
                    "condition_id": condition, "ingredient_id": component.id,
                    "name": component.name,
                    "concentration": float(concentrations.get(component.id, component.concentration)),
                    "unit": component.unit, "fixed": component.fixed,
                })
        samples = []
        order = [(condition, replicate + 1) for replicate in range(replicates) for condition in condition_ids]
        rng.shuffle(order)
        capacity = block_size - blank_controls
        for index, (condition, replicate) in enumerate(order):
            samples.append({
                "sample_id": f"sample_{index + 1:06d}", "condition_id": condition,
                "replicate": replicate, "block_id": f"block_{index // capacity + 1:03d}",
                "role": "sample", "organism_id": context.organism.id,
            })
        for block in range(math.ceil(len(order) / capacity)):
            for control in range(blank_controls):
                samples.append({
                    "sample_id": f"blank_{block + 1:03d}_{control + 1:03d}", "condition_id": "blank",
                    "replicate": control + 1, "block_id": f"block_{block + 1:03d}",
                    "role": "blank", "organism_id": "",
                })
        if blank_controls:
            for component in context.medium.components:
                recipes.append({
                    "condition_id": "blank", "ingredient_id": component.id, "name": component.name,
                    "concentration": component.concentration, "unit": component.unit, "fixed": True,
                })
        with tempfile.TemporaryDirectory(prefix=".design-", dir=context.output_dir) as temporary:
            staged = Path(temporary)
            candidates.to_csv(staged / "candidates.csv", index=False)
            design.to_csv(staged / "design.csv", index=False)
            pd.DataFrame(recipes).to_csv(staged / "formulations.csv", index=False)
            pd.DataFrame(samples).to_csv(staged / "samples.csv", index=False)
            write_json(staged / "factors.json", factors)
            hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in staged.iterdir()}
            record = {
                "schema_version": 1, "run_id": run_id, "session_id": session,
                "organism_id": context.organism.id, "medium_id": context.medium.id,
                "purpose": context.organism.purpose, "request": request,
                "input_sha256": context.input_sha256, "output_sha256": hashes,
                "method": "maxpro_unit_hypercube", "layout": "randomized_blocks",
                "quality": {"criterion": float(optimized["criterion_value"]),
                            "iterations": int(optimized["n_iterations"]),
                            "converged": bool(optimized["converged"])},
                "engine": execution_metadata(),
                "scope": "Design over supplied reviewed bounds; biological performance not predicted",
            }
            write_json(staged / "run.json", record)
            context._verify_inputs()
            tracker.record_tool_call("numerical", "maxpro", request,
                                     output_data={"output_sha256": hashes, "quality": record["quality"]})
            tracker.record_decision("admission", "case_bound_review", report,
                                    "admitted", ["admitted", "excluded"], "Every factor has reviewed scoped bounds")
            finalized = True
            tracker.end_session(success=True)
            if destination.exists():
                raise ProjectError(f"Design output already exists: {destination}")
            staged.rename(destination)
        return destination
    except Exception as error:
        if not finalized:
            tracker.end_session(success=False, error=str(error))
        raise


def verify_run(context: ProjectContext, run_id: str) -> tuple[Path, dict[str, Any]]:
    """Verify run membership and artifact bytes before consuming experimental results."""
    context._verify_inputs()
    identifier(run_id, "run_id")
    directory = local_path(context.output_dir, run_id)
    try:
        record = json.loads((directory / "run.json").read_text())
        if record["input_sha256"] != context.input_sha256 or record["run_id"] != run_id:
            raise ProjectError("Design run belongs to different frozen inputs")
        required = {"candidates.csv", "design.csv", "formulations.csv", "samples.csv", "factors.json"}
        if set(record["output_sha256"]) != required:
            raise ProjectError("Design output membership differs from the required artifacts")
        for filename, expected in record["output_sha256"].items():
            path = local_path(directory, filename)
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ProjectError(f"Design output hash mismatch: {filename}")
    except (OSError, KeyError, TypeError, json.JSONDecodeError) as error:
        raise ProjectError(f"Cannot verify design run: {error}") from error
    return directory, record
