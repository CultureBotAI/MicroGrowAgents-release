"""Creation and verification of portable, independently frozen organism cases."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from microgrowagents.corpus import CorpusSelection, json_bytes
from microgrowagents.projects.evidence import bound_report, local_path, read_evidence
from microgrowagents.projects.models import Medium, Organism, ProjectError, fields, read_medium
from microgrowagents.utils.checksums import compute_paths_checksums, verify_paths_checksums


def write_json(path: Path, value: Any) -> None:
    """Write a new JSON artifact, refusing to overwrite a prior record."""
    with path.open("xb") as handle:
        handle.write(json_bytes(value))


def _input_paths(root: Path) -> list[str]:
    if (root / "inputs").is_symlink():
        raise ProjectError("Frozen inputs cannot be a directory symlink")
    paths = ["project.json"]
    for path in sorted((root / "inputs").rglob("*")):
        if path.is_symlink():
            raise ProjectError("Frozen inputs cannot contain symlinks")
        if path.is_file():
            paths.append(path.relative_to(root).as_posix())
    return paths


def _import_medium(db_path: Path, organism: Organism, medium: Medium) -> None:
    import duckdb

    from microgrowagents.database.schema import create_schema
    from microgrowagents.projects.models import MASS, MOLAR, convert

    with duckdb.connect(str(db_path)) as conn:
        create_schema(conn)
        conn.execute("BEGIN TRANSACTION")
        conn.execute(
            "INSERT INTO organisms (id, name, rank, lineage) VALUES (?, ?, 'strain', ?)",
            [organism.id, organism.name, json.dumps({"strain": organism.strain, "taxon_id": organism.taxon_id})],
        )
        conn.execute(
            "INSERT INTO media (id, name, source) VALUES (?, ?, 'user_supplied_case')",
            [medium.id, medium.name],
        )
        # This records the submitted association, not observed growth.
        conn.execute(
            "INSERT INTO organism_media (id, organism_id, media_id, source) "
            "VALUES (1, ?, ?, 'user_supplied_starting_medium_unvalidated')",
            [organism.id, medium.id],
        )
        for index, component in enumerate(medium.components, start=1):
            conn.execute(
                "INSERT INTO ingredients (id, name, chebi_id, molecular_weight, category) "
                "VALUES (?, ?, ?, ?, 'ingredient')",
                [component.id, component.name,
                 component.id if component.id.startswith("CHEBI:") else None,
                 component.molecular_weight],
            )
            mmol = component.molar(component.concentration) if (
                component.unit in MOLAR or component.molecular_weight is not None
            ) else None
            grams = convert(component.concentration, component.unit, "g/L", component.molecular_weight) if (
                component.unit in MASS or component.molecular_weight is not None
            ) else None
            conn.execute(
                "INSERT INTO media_ingredients "
                "(id, media_id, ingredient_id, amount, unit, grams_per_liter, mmol_per_liter, role) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [index, medium.id, component.id, component.concentration, component.unit,
                 grams, mmol, "|".join(component.roles)],
            )
        conn.execute("COMMIT")


def _scientific_state(db_path: Path) -> dict[str, str]:
    """Fingerprint all imported scientific rows, excluding append-only execution provenance."""
    import duckdb

    tables = ("media", "ingredients", "media_ingredients", "organisms", "organism_media",
              "genome_metadata", "genome_annotations")
    with duckdb.connect(str(db_path), read_only=True) as conn:
        return {
            table: hashlib.sha256(json_bytes(conn.execute(
                f"SELECT * FROM {table} ORDER BY ALL"
            ).fetchall())).hexdigest()
            for table in tables
        }


@dataclass(frozen=True)
class ProjectContext:
    """All project paths and scientific inputs, without repository-global defaults."""

    root: Path
    organism: Organism
    medium: Medium
    config: dict[str, Any]

    @property
    def db_path(self) -> Path:
        """Return the confined mutable case database."""
        return local_path(self.root, "state/case.duckdb")

    @property
    def cache_dir(self) -> Path:
        """Return the confined case cache."""
        return local_path(self.root, "cache")

    @property
    def output_dir(self) -> Path:
        """Return the confined case output directory."""
        return local_path(self.root, "outputs")

    @property
    def provenance_dir(self) -> Path:
        """Return the confined directory for case execution records."""
        return local_path(self.root, "provenance")

    @property
    def corpus_selection(self) -> CorpusSelection | None:
        """Return the explicit case-local corpus selection, if declared."""
        value = self.config.get("corpus")
        if value is None:
            return None
        fields(value, {"directory", "version", "ledger_sha256"},
               {"directory", "version", "ledger_sha256"}, "corpus selection")
        return CorpusSelection(local_path(self.root, value["directory"]),
                               value["version"], value["ledger_sha256"])

    @classmethod
    def load(cls, directory: Path) -> ProjectContext:
        """Verify the frozen case before exposing its inputs or database."""
        root = Path(directory).resolve()
        try:
            manifest = json.loads((root / "input_manifest.json").read_text())
            if set(manifest["checksums"]) != set(_input_paths(root)):
                raise ProjectError("Frozen input manifest membership changed")
            checked = verify_paths_checksums(manifest, root=root)
            if not checked["valid"] or not checked["combined_sha256_matches"]:
                raise ProjectError("Frozen input manifest verification failed")
            config = json.loads((root / "project.json").read_text())
        except (OSError, KeyError, TypeError, json.JSONDecodeError) as error:
            raise ProjectError(f"Cannot load frozen project inputs: {error}") from error
        fields(config, {"schema_version", "organism_id", "medium_id", "corpus", "assets", "workspace"},
               {"schema_version", "organism_id", "medium_id", "assets"}, "project")
        if type(config["schema_version"]) is not int or config["schema_version"] != 1:
            raise ProjectError("Unsupported project schema version")
        organism = Organism.read(root / "inputs/organism.yaml")
        medium = read_medium(root / "inputs/medium.yaml")
        from microgrowagents.projects.workspace import verify_case_binding
        verify_case_binding(Path(directory), organism, config.get("workspace"))
        if config["organism_id"] != organism.id or config["medium_id"] != medium.id:
            raise ProjectError("Project identity differs from its declared inputs")
        context = cls(root, organism, medium, config)
        context._validate_state()
        return context

    def _validate_state(self) -> None:
        """Check database identity, medium rows, optional assets and evidence."""
        import duckdb

        if not self.db_path.is_file():
            raise ProjectError("Case database is missing; recreate from the frozen inputs")
        with duckdb.connect(str(self.db_path), read_only=True) as conn:
            media = conn.execute("SELECT id, name FROM media").fetchall()
            organisms = conn.execute("SELECT id, name FROM organisms").fetchall()
            actual = conn.execute(
                "SELECT ingredient_id, amount, unit, role FROM media_ingredients "
                "WHERE media_id = ? ORDER BY ingredient_id", [self.medium.id],
            ).fetchall()
            expected = sorted((c.id, c.concentration, c.unit, "|".join(c.roles)) for c in self.medium.components)
            if media != [(self.medium.id, self.medium.name)] or organisms != [(self.organism.id, self.organism.name)]:
                raise ProjectError("Case database has unrelated organism or medium identities")
            if actual != expected:
                raise ProjectError("Case database composition differs from frozen medium input")
        expected_state = json.loads((self.root / "inputs/database_state.json").read_text())
        if _scientific_state(self.db_path) != expected_state:
            raise ProjectError("Case database scientific state differs from the frozen import")
        read_evidence(self.root / "inputs/evidence")
        if self.corpus_selection is not None:
            self.corpus_selection.load()
        constraints = self.root / "inputs/constraints.yaml"
        if constraints.is_file():
            from microgrowagents.projects.constraints import read_constraints
            read_constraints(constraints, self.medium)
        response = self.root / "inputs/response.yaml"
        if response.is_file():
            from microgrowagents.projects.responses import read_response
            contract = read_response(response)
            if self.organism.endpoint is not None and self.organism.endpoint != contract["endpoint"]:
                raise ProjectError("Response endpoint does not match the organism profile")
        if self.config["assets"]:
            from microgrowagents.projects.assets import validate_assets
            validate_assets(self)

    def recommend(self) -> dict[str, Any]:
        """Report the admitted design domain and supplied medium coverage."""
        self._verify_inputs()
        return bound_report(self.organism, self.medium,
                            read_evidence(self.root / "inputs/evidence"), self.corpus_selection)

    def _verify_inputs(self) -> None:
        # Re-open so a long-lived context cannot bypass changes made after construction.
        current = ProjectContext.load(self.root)
        if current.organism != self.organism or current.medium != self.medium or current.config != self.config:
            raise ProjectError("Project context differs from current frozen inputs")

    def validate(self) -> dict[str, Any]:
        """Return explicit readiness, including unavailable optional capabilities."""
        self._verify_inputs()
        report = self.recommend()
        return {
            "valid": True, "schema_version": 1,
            "organism_id": self.organism.id, "medium_id": self.medium.id,
            "database": str(self.db_path),
            "input_sha256": self.input_sha256,
            "capabilities": {
                "design": {"available": report["success"], "reasons": report["blockers"]},
                "genome_annotations": {"available": "gff3" in self.config["assets"]},
                "model_fba": {"available": "model" in self.config["assets"]},
                "response_analysis": {"available": (self.root / "inputs/response.yaml").is_file()},
                "automatic_reconstruction": {"available": False, "reason": "External validated reconstruction required"},
                "experimental_agents": {"available": False, "reason": "Held-back agents are not case capabilities"},
            },
        }

    @property
    def input_sha256(self) -> str:
        """Return the verified combined identity of the immutable inputs."""
        return str(json.loads((self.root / "input_manifest.json").read_text())["combined_sha256"])


def _copy_evidence(source: Path, target: Path) -> None:
    source_records = read_evidence(source.parent, filename=source.name)
    target.mkdir(parents=True)
    shutil.copyfile(source, target / "records.yaml")
    for record in source_records.values():
        source_file = record["source"]["file"]
        original = local_path(source.parent, source_file)
        destination = local_path(target, source_file)
        if destination == target / "records.yaml":
            raise ProjectError("Evidence source cannot replace its record file")
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() and destination.read_bytes() != original.read_bytes():
            raise ProjectError("Conflicting evidence source artifacts")
        if not destination.exists():
            shutil.copyfile(original, destination)
    read_evidence(target)


def _copy_corpus(selection: CorpusSelection, root: Path) -> dict[str, str]:
    selection.load()
    family = selection.directory.resolve().parent
    version_dir = selection.directory.resolve().name
    target = root / "inputs/corpus" / version_dir
    target.mkdir(parents=True)
    raw = (selection.directory / "ledger.json").read_bytes()
    (target / "ledger.json").write_bytes(raw)
    for item in json.loads(raw).get("review_dependencies", []):
        source = (selection.directory / item["path"]).resolve()
        relative = source.relative_to(family)
        destination = local_path(root / "inputs/corpus", relative.as_posix())
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    return {"directory": target.relative_to(root).as_posix(), "version": selection.version,
            "ledger_sha256": selection.ledger_sha256}


def create_project(
    organism_file: Path,
    medium_file: Path,
    output_dir: Path,
    *,
    evidence_file: Path | None = None,
    constraints_file: Path | None = None,
    response_file: Path | None = None,
    genome_fasta: Path | None = None,
    genome_gff3: Path | None = None,
    model_file: Path | None = None,
    exchange_file: Path | None = None,
    corpus_selection: CorpusSelection | None = None,
) -> ProjectContext:
    """Validate and freeze an isolated case atomically, preserving existing directories."""
    organism = Organism.read(Path(organism_file))
    medium = read_medium(Path(medium_file))
    target = Path(output_dir).absolute()
    from microgrowagents.projects.workspace import case_binding
    sources = [Path(p) for p in (organism_file, medium_file, evidence_file, constraints_file,
                                response_file, genome_fasta, genome_gff3, model_file, exchange_file)
               if p is not None]
    if corpus_selection is not None:
        sources.append(corpus_selection.directory)
    binding = case_binding(target, organism, sources)
    if target.exists() or target.is_symlink():
        raise ProjectError(f"Project directory already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".mga-case-", dir=target.parent) as temporary:
        root = Path(temporary) / "case"
        for name in ("inputs", "state", "outputs", "cache", "provenance"):
            (root / name).mkdir(parents=True)
        shutil.copyfile(organism_file, root / "inputs/organism.yaml")
        (root / "inputs/medium.yaml").write_text(yaml.safe_dump(medium.document(), sort_keys=True), encoding="utf-8")
        # Keep exact source bytes as well as the normalized import.
        shutil.copyfile(medium_file, root / ("inputs/source_medium" + Path(medium_file).suffix))
        config: dict[str, Any] = {
            "schema_version": 1, "organism_id": organism.id, "medium_id": medium.id, "assets": {},
        }
        if binding is not None:
            config["workspace"] = binding
        if evidence_file is not None:
            _copy_evidence(Path(evidence_file), root / "inputs/evidence")
        for source, name in ((constraints_file, "constraints.yaml"), (response_file, "response.yaml")):
            if source is not None:
                shutil.copyfile(source, root / "inputs" / name)
        for name, source, filename in (
            ("fasta", genome_fasta, "genome.fna"), ("gff3", genome_gff3, "genome.gff3"),
            ("model", model_file, "model.xml"), ("exchanges", exchange_file, "exchanges.yaml"),
        ):
            if source is not None:
                destination = root / "inputs" / filename
                shutil.copyfile(source, destination)
                config["assets"][name] = destination.relative_to(root).as_posix()
        if corpus_selection is not None:
            config["corpus"] = _copy_corpus(corpus_selection, root)
        write_json(root / "project.json", config)
        _import_medium(root / "state/case.duckdb", organism, medium)
        context = ProjectContext(root, organism, medium, config)
        if config["assets"]:
            from microgrowagents.projects.assets import import_assets
            import_assets(context)
        write_json(root / "inputs/database_state.json", _scientific_state(context.db_path))
        manifest = compute_paths_checksums(_input_paths(root), root=root)
        manifest.pop("root", None)
        write_json(root / "input_manifest.json", manifest)
        # Ownership is checked at the final location; this directory is still temporary.
        context._validate_state()
        # Refuse a directory created by another process during preparation.
        if target.exists():
            raise ProjectError(f"Project directory already exists: {target}")
        root.rename(target)
    return ProjectContext.load(target)
