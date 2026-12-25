"""Optional, explicitly scoped genome and supplied-model adapters."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from sys import platform
from typing import Any

from microgrowagents.projects.context import ProjectContext
from microgrowagents.projects.evidence import local_path
from microgrowagents.projects.models import ProjectError, fields, number, read_yaml, schema_version, text


def fasta_lengths(path: Path) -> dict[str, int]:
    """Validate real nucleotide FASTA records, rejecting placeholders and duplicate IDs."""
    lengths: dict[str, int] = {}
    current: str | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith(">"):
            header = line[1:].split()
            if not header or header[0] in lengths:
                raise ProjectError("FASTA requires unique nonempty contig identities")
            current = header[0]
            lengths[current] = 0
        else:
            if current is None or set(line.upper()) - set("ACGTRYSWKMBDHVN"):
                raise ProjectError("Invalid nucleotide FASTA sequence or placeholder")
            lengths[current] += len(line)
    if not lengths or any(length == 0 for length in lengths.values()):
        raise ProjectError("FASTA requires nonempty sequence records")
    return lengths


def _genome_features(context: ProjectContext) -> list[dict[str, Any]]:
    from microgrowagents.parsers.gff3_parser import GFF3Parser

    assets = context.config["assets"]
    if not context.organism.genome_id or not context.organism.assembly_accession:
        raise ProjectError("Genome input requires explicit genome_id and assembly_accession")
    lengths = fasta_lengths(local_path(context.root, assets["fasta"]))
    annotation_path = local_path(context.root, assets["gff3"])
    feature_lines = []
    for line in annotation_path.read_text(encoding="utf-8").splitlines():
        if line == "##FASTA":
            break
        if line and not line.startswith("#"):
            if len(line.split("\t")) != 9:
                raise ProjectError("GFF3 feature must contain exactly nine tab-separated fields")
            feature_lines.append(line)
    _, features = GFF3Parser().parse_file(annotation_path)
    if len(features) != len(feature_lines):
        raise ProjectError("GFF3 contains unparsed annotation features")
    if not features:
        raise ProjectError("GFF3 contains no annotation features")
    ids: set[str] = set()
    for feature in features:
        contig = feature.get("seqid")
        start, end = feature.get("start"), feature.get("end")
        if contig not in lengths:
            raise ProjectError("Annotation contig does not occur in the selected FASTA")
        if type(start) is not int or type(end) is not int or not 1 <= start <= end <= lengths[contig]:
            raise ProjectError("Annotation coordinates fall outside the selected contig sequence")
        feature_id = feature.get("ID")
        if not isinstance(feature_id, str) or not feature_id or feature_id in ids:
            raise ProjectError("GFF3 feature IDs must be present and unique")
        ids.add(feature_id)
    return features


def _asset_shape(context: ProjectContext) -> dict[str, str]:
    assets = fields(context.config["assets"], {"fasta", "gff3", "model", "exchanges"}, set(), "assets")
    if ("fasta" in assets) != ("gff3" in assets):
        raise ProjectError("Genome capability requires both FASTA and GFF3")
    if ("model" in assets) != ("exchanges" in assets):
        raise ProjectError("Model capability requires both SBML and a reviewed exchange map")
    for relative in assets.values():
        if not local_path(context.root, relative).is_file():
            raise ProjectError("A declared optional asset is missing")
    return assets


def import_assets(context: ProjectContext) -> None:
    """Load validated annotations without NCBI requests or shared caches."""
    assets = _asset_shape(context)
    if "gff3" in assets:
        from microgrowagents.database.genome_loader import GenomeDataLoader

        _genome_features(context)
        loader = GenomeDataLoader(context.db_path, cache_file=context.cache_dir / "biosample.json")
        try:
            taxon = context.organism.taxon_id
            loader.load_single_genome(
                local_path(context.root, assets["gff3"]),
                genome_id=context.organism.genome_id,
                organism_metadata={
                    "organism_name": context.organism.name,
                    "taxid": taxon.split(":")[1] if taxon else None,
                    "strain": context.organism.strain,
                    "biosample_id": context.organism.biosample,
                },
            )
            loader.conn.execute(
                "UPDATE genome_metadata SET organism_id = ?, metadata_json = ? WHERE genome_id = ?",
                [context.organism.id, json.dumps({
                    "assembly_accession": context.organism.assembly_accession,
                    "taxon_id": taxon, "strain": context.organism.strain,
                    "identity_basis": "operator_supplied_frozen_profile",
                }), context.organism.genome_id],
            )
        finally:
            loader.close()
    if "model" in assets:
        load_model(context)


def validate_assets(context: ProjectContext) -> None:
    """Recheck asset scope and loaded genome membership against the frozen case."""
    import duckdb

    assets = _asset_shape(context)
    if "gff3" in assets:
        features = _genome_features(context)
        with duckdb.connect(str(context.db_path), read_only=True) as conn:
            genomes = conn.execute("SELECT genome_id, organism_id FROM genome_metadata").fetchall()
            expected = [(context.organism.genome_id, context.organism.id)]
            if genomes != expected:
                raise ProjectError("Loaded genome identity differs from the frozen case")
            actual = conn.execute(
                "SELECT genome_id, feature_id, contig_id, start_pos, end_pos "
                "FROM genome_annotations ORDER BY feature_id"
            ).fetchall()
            expected_features = sorted(
                (context.organism.genome_id, f["ID"], f["seqid"], f["start"], f["end"]) for f in features
            )
            if actual != expected_features:
                raise ProjectError("Loaded genome annotations differ from the frozen case")
    if "model" in assets:
        load_model(context)


def load_model(context: ProjectContext) -> tuple[Any, dict[str, Any]]:
    """Require a reviewed model identity and complete component/exchange accounting."""
    assets = _asset_shape(context)
    if "model" not in assets:
        raise ProjectError("No supplied model and exchange map were enabled for this case")
    path = local_path(context.root, assets["model"])
    mapping = read_yaml(local_path(context.root, assets["exchanges"]))
    keys = {"schema_version", "organism_id", "strain", "model_sha256", "reviewed_by", "reference",
            "flux_unit", "objective", "exchanges", "omitted_components"}
    fields(mapping, keys, keys, "model exchange mapping")
    schema_version(mapping)
    if mapping["organism_id"] != context.organism.id or mapping["strain"] != context.organism.strain:
        raise ProjectError("Model review scope does not match the case organism and strain")
    if mapping["model_sha256"] != hashlib.sha256(path.read_bytes()).hexdigest():
        raise ProjectError("Reviewed model SHA256 does not match the supplied SBML")
    for key in ("reviewed_by", "reference", "objective"):
        text(mapping[key], "model." + key)
    if mapping["flux_unit"] != "mmol/gDW/h":
        raise ProjectError("Model uptake limits must explicitly use mmol/gDW/h")
    if not isinstance(mapping["exchanges"], list) or not isinstance(mapping["omitted_components"], dict):
        raise ProjectError("Model exchanges and omitted_components must be explicit")
    ingredients = {c.id for c in context.medium.components}
    mapped: set[str] = set()
    medium: dict[str, float] = {}
    for item in mapping["exchanges"]:
        fields(item, {"ingredient_id", "reaction_id", "max_uptake"},
               {"ingredient_id", "reaction_id", "max_uptake"}, "exchange")
        ingredient = text(item["ingredient_id"], "exchange ingredient")
        reaction = text(item["reaction_id"], "exchange reaction")
        if ingredient not in ingredients or ingredient in mapped or reaction in medium:
            raise ProjectError("Exchange mapping has unknown or duplicate component/reaction identities")
        mapped.add(ingredient)
        medium[reaction] = number(item["max_uptake"], "max_uptake")
    omitted = mapping["omitted_components"]
    if set(omitted) & mapped or mapped | set(omitted) != ingredients:
        raise ProjectError("Every medium component must have an exchange or an explicit omission")
    for reason in omitted.values():
        text(reason, "component omission reason")

    from microgrowagents._optional import import_optional
    import_optional("cobra", "metabolic")
    from cobra.io import read_sbml_model

    # COBRA 0.30 mistakes Darwin for Windows and rejects long string paths (#1086).
    # A short descriptor path preserves libSBML's original byte/encoding handling (#1089).
    if platform == "darwin" and len(str(path)) >= 260:
        with path.open("rb") as source:
            model = read_sbml_model(f"/dev/fd/{source.fileno()}")
    else:
        model = read_sbml_model(str(path))
    model.solver = "glpk"
    exchanges = {reaction.id for reaction in model.exchanges}
    if set(medium) - exchanges:
        raise ProjectError("Mapping names reactions that are not model exchanges")
    if mapping["objective"] not in model.reactions:
        raise ProjectError("Reviewed objective is absent from the model")
    model.objective = mapping["objective"]
    model.objective_direction = "max"
    # COBRA medium assignment closes uptake on all unlisted exchanges.
    model.medium = medium
    return model, mapping


def evaluate_model(context: ProjectContext) -> dict[str, Any]:
    """Run supplied-model FBA, recording solver results without a growth-validation claim."""
    from microgrowagents.provenance.tracker import ProvenanceTracker

    context._verify_inputs()
    model, mapping = load_model(context)
    tracker = ProvenanceTracker(context.db_path, context.provenance_dir)
    session = tracker.start_session("ProjectFBA", "supplied model evaluation",
                                    {"input_sha256": context.input_sha256, "mapping": mapping})
    finalized = False
    try:
        solution = model.optimize(raise_error=True)
        value = float(solution.objective_value)
        if solution.status != "optimal" or not math.isfinite(value):
            raise ProjectError(f"Model optimization did not return a finite optimum: {solution.status}")
        result = {
            "status": solution.status, "objective_value": value, "objective": mapping["objective"],
            "objective_direction": "max",
            "medium": model.medium, "flux_unit": mapping["flux_unit"], "solver": "glpk",
            "model_sha256": mapping["model_sha256"], "input_sha256": context.input_sha256,
            "session_id": session,
            "interpretation": "Supplied-model feasibility, not experimentally validated growth",
        }
        context._verify_inputs()
        finalized = True
        tracker.end_session(success=True, result=result)
        return result
    except Exception as error:
        if not finalized:
            tracker.end_session(success=False, error=str(error))
        raise
