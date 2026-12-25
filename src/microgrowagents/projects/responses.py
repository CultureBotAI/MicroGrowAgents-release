"""Declared scalar-response analysis, with assay and sample-identity checks."""

from __future__ import annotations

import hashlib
import io
import tempfile
from pathlib import Path
from typing import Any

from microgrowagents.projects.context import ProjectContext, write_json
from microgrowagents.projects.design import verify_run
from microgrowagents.projects.evidence import local_path
from microgrowagents.projects.models import (
    ProjectError, fields, identifier, number, read_yaml, schema_version, text,
)

ASSAY_FIELDS = ("instrument", "assay", "endpoint", "unit", "wavelength_nm", "time", "time_unit")


def read_response(path: Path) -> dict[str, Any]:
    """Validate an explicit scalar measurement contract without campaign defaults."""
    contract = read_yaml(path)
    keys = {"schema_version", *ASSAY_FIELDS, "control_correction", "missing_policy", "inclusion_rule"}
    fields(contract, keys, keys, "response contract")
    schema_version(contract)
    for key in ("instrument", "assay", "endpoint", "unit", "time_unit"):
        text(contract[key], key)
    number(contract["time"], "response time")
    if contract["wavelength_nm"] is not None:
        number(contract["wavelength_nm"], "wavelength_nm")
    if contract["control_correction"] not in {"none", "plate_mean_blank"}:
        raise ProjectError("Unsupported control correction")
    if contract["missing_policy"] not in {"error", "record"}:
        raise ProjectError("missing_policy must be error or record")
    if contract["inclusion_rule"] != "all_declared_scalar_observations":
        raise ProjectError("Only explicit scalar observations are supported; no implicit fit-quality filter")
    return contract


def analyze_responses(
    context: ProjectContext, run_id: str, results_file: Path, analysis_id: str,
) -> Path:
    """Validate scalar measurements, preserve missingness, and summarize by design condition."""
    import numpy as np
    import pandas as pd

    from microgrowagents.provenance.tracker import ProvenanceTracker

    directory, design_record = verify_run(context, run_id)
    from microgrowagents.projects.workspace import case_binding
    case_binding(context.root, context.organism, [Path(results_file)])
    identifier(analysis_id, "analysis_id")
    contract_path = context.root / "inputs/response.yaml"
    if not contract_path.is_file():
        raise ProjectError("No response contract was enabled for this case")
    contract = read_response(contract_path)
    if context.organism.endpoint is not None and context.organism.endpoint != contract["endpoint"]:
        raise ProjectError("Response endpoint does not match the organism profile")
    samples = pd.read_csv(directory / "samples.csv", keep_default_na=False)
    raw = Path(results_file).read_bytes()
    values = pd.read_csv(io.BytesIO(raw))
    required = {"sample_id", "condition_id", "block_id", "role", "value", *ASSAY_FIELDS}
    if not required.issubset(values.columns):
        raise ProjectError(f"Missing response columns: {sorted(required - set(values.columns))}")
    if values["sample_id"].isna().any() or values["sample_id"].duplicated().any():
        raise ProjectError("Response sample identities must be present and unique")
    known = set(samples["sample_id"])
    present = set(values["sample_id"])
    if present - known:
        raise ProjectError("Results contain an unregistered sample identity")
    missing_samples = sorted(known - present)
    if missing_samples and contract["missing_policy"] == "error":
        raise ProjectError("Results omit declared sample identities")
    identities = samples.set_index("sample_id")
    for key in ("condition_id", "block_id", "role"):
        expected = values["sample_id"].map(identities[key])
        if not values[key].eq(expected).all():
            raise ProjectError(f"Result {key} does not match the design sample")
    for key in ("replicate", "organism_id"):
        if key in values:
            expected = values["sample_id"].map(identities[key])
            if not values[key].fillna("").eq(expected).all():
                raise ProjectError(f"Result {key} does not match the design sample")
    for key in ASSAY_FIELDS:
        expected_value = contract[key]
        if expected_value is None:
            matches = values[key].isna()
        else:
            matches = values[key].eq(expected_value)
        if not matches.all():
            raise ProjectError(f"Result {key} differs from the declared assay contract")
    try:
        numeric = pd.to_numeric(values["value"], errors="raise")
    except (ValueError, TypeError) as error:
        raise ProjectError("Response values must be numeric or explicitly missing") from error
    if np.isinf(numeric.to_numpy(dtype=float)).any():
        raise ProjectError("Response values must be finite")
    missing_values = values.loc[numeric.isna(), "sample_id"].tolist()
    if missing_values and contract["missing_policy"] == "error":
        raise ProjectError("Missing response values")
    values["value"] = numeric
    values["adjusted_value"] = numeric
    if contract["control_correction"] == "plate_mean_blank":
        blanks = values.loc[(values["role"] == "blank") & numeric.notna()]
        baseline = blanks.groupby("block_id")["value"].mean()
        measured_blocks = set(values.loc[values["role"] == "sample", "block_id"])
        if measured_blocks - set(baseline.index):
            raise ProjectError("Every measured block requires a finite declared blank control")
        values["adjusted_value"] = numeric - values["block_id"].map(baseline)
    experimental = values.loc[values["role"] == "sample"]
    summary = experimental.groupby("condition_id")["adjusted_value"].agg(["count", "mean", "std"])
    planned = samples.loc[samples["role"] == "sample"].groupby("condition_id").size()
    summary = summary.reindex(planned.index)
    summary["count"] = summary["count"].fillna(0).astype(int)
    summary["planned_count"] = planned
    summary["missing_count"] = summary["planned_count"] - summary["count"]
    summary["unit"] = contract["unit"]

    analyses = local_path(directory, "analyses")
    analyses.mkdir(exist_ok=True)
    destination = analyses / analysis_id
    if destination.exists():
        raise ProjectError(f"Analysis output already exists: {destination}")
    tracker = ProvenanceTracker(context.db_path, context.provenance_dir)
    inputs = {
        "input_sha256": context.input_sha256,
        "design_run_sha256": hashlib.sha256((directory / "run.json").read_bytes()).hexdigest(),
        "results_sha256": hashlib.sha256(raw).hexdigest(),
        "contract_sha256": hashlib.sha256(contract_path.read_bytes()).hexdigest(),
    }
    session = tracker.start_session("ProjectResponse", "declared scalar response summary", inputs)
    finalized = False
    try:
        with tempfile.TemporaryDirectory(prefix=".analysis-", dir=analyses) as temporary:
            staged = Path(temporary)
            summary.to_csv(staged / "summary.csv")
            values.to_csv(staged / "observations.csv", index=False)
            (staged / "received_results.csv").write_bytes(raw)
            record = {
                "schema_version": 1, "analysis_id": analysis_id, "run_id": run_id,
                "session_id": session, **inputs, "contract": contract,
                "missing_samples": missing_samples, "missing_values": missing_values,
                "design_session_id": design_record["session_id"],
                "output_sha256": {
                    path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in staged.iterdir()
                },
            }
            write_json(staged / "analysis.json", record)
            verify_run(context, run_id)
            finalized = True
            tracker.end_session(success=True, result=record)
            if destination.exists():
                raise ProjectError(f"Analysis output already exists: {destination}")
            staged.rename(destination)
        return destination
    except Exception as error:
        if not finalized:
            tracker.end_session(success=False, error=str(error))
        raise
