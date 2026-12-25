"""
Model cache management for genome-scale metabolic models.

This utility handles caching, retrieval, and validation of reconstructed
metabolic models (SBML format) to avoid redundant reconstruction operations.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

import duckdb


class ModelCache:
    """Cache manager for genome-scale metabolic models."""

    def __init__(
        self,
        db_path: Optional[Path] = None,
        models_dir: Optional[Path] = None,
    ):
        """
        Initialize model cache manager.

        Args:
            db_path: Path to DuckDB database. If None, uses default location.
            models_dir: Base directory for model files. If None, uses default.

        Example:
            >>> cache = ModelCache()  # doctest: +SKIP
            >>> model_path = cache.get_model("SAMN31331780", "carveme")  # doctest: +SKIP
        """
        if db_path is None:
            db_path = Path("data/processed/microgrow.duckdb")
        if models_dir is None:
            models_dir = Path("data/processed/models")

        self.db_path = Path(db_path)
        self.models_dir = Path(models_dir)

        # Ensure directories exist
        for tool in ["carveme", "modelseed", "gapseq", "consensus"]:
            (self.models_dir / tool).mkdir(parents=True, exist_ok=True)

        # Cache directory for metadata JSON files
        self.cache_dir = self.models_dir / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def get_model_path(
        self, genome_id: str, tool: str, version: int = 1
    ) -> Path:
        """
        Get the file path for a model.

        Args:
            genome_id: Genome ID (BioSample ID)
            tool: Reconstruction tool (carveme, modelseed, gapseq, consensus)
            version: Model version number (default: 1)

        Returns:
            Path where model should be/is stored

        Example:
            >>> cache = ModelCache()  # doctest: +SKIP
            >>> path = cache.get_model_path("SAMN31331780", "carveme")  # doctest: +SKIP
            >>> print(path)  # doctest: +SKIP
            data/processed/models/carveme/SAMN31331780_carveme_v1.xml
        """
        model_id = f"{genome_id}_{tool}_v{version}"
        return self.models_dir / tool / f"{model_id}.xml"

    def model_exists(
        self, genome_id: str, tool: str, version: int = 1
    ) -> bool:
        """
        Check if a model exists in cache.

        Args:
            genome_id: Genome ID
            tool: Reconstruction tool
            version: Model version number

        Returns:
            True if model file exists

        Example:
            >>> cache = ModelCache()  # doctest: +SKIP
            >>> exists = cache.model_exists("SAMN31331780", "carveme")  # doctest: +SKIP
        """
        model_path = self.get_model_path(genome_id, tool, version)
        return model_path.exists()

    def save_model_metadata(
        self,
        genome_id: str,
        tool: str,
        file_path: Path,
        num_reactions: int,
        num_metabolites: int,
        num_genes: int,
        fba_feasible: bool,
        max_growth_rate: float,
        reconstruction_params: Optional[Dict[str, Any]] = None,
        version: int = 1,
    ) -> str:
        """
        Save model metadata to database.

        Args:
            genome_id: Genome ID
            tool: Reconstruction tool
            file_path: Path to SBML model file
            num_reactions: Number of reactions in model
            num_metabolites: Number of metabolites
            num_genes: Number of genes
            fba_feasible: Whether FBA optimization succeeds
            max_growth_rate: Maximum growth rate (1/h)
            reconstruction_params: Tool-specific parameters (optional)
            version: Model version number

        Returns:
            Model ID

        Example:
            >>> cache = ModelCache()  # doctest: +SKIP
            >>> model_id = cache.save_model_metadata(  # doctest: +SKIP
            ...     genome_id="SAMN31331780",
            ...     tool="carveme",
            ...     file_path=Path("models/model.xml"),
            ...     num_reactions=1500,
            ...     num_metabolites=1200,
            ...     num_genes=800,
            ...     fba_feasible=True,
            ...     max_growth_rate=0.5
            ... )
        """
        model_id = f"{genome_id}_{tool}_v{version}"

        with duckdb.connect(str(self.db_path)) as conn:
            # Check if tables exist
            tables_exist = (conn.execute(
                """
                SELECT COUNT(*) FROM information_schema.tables
                WHERE table_name = 'gem_models'
                """
            ).fetchone() or [0])[0]

            if tables_exist == 0:
                raise RuntimeError(
                    "GEM tables not found. Run migration script first: "
                    "python scripts/schema/migrate_add_gem_tables.py"
                )

            # Insert or update model metadata
            conn.execute(
                """
                INSERT OR REPLACE INTO gem_models (
                    model_id,
                    genome_id,
                    reconstruction_tool,
                    file_path,
                    num_reactions,
                    num_metabolites,
                    num_genes,
                    fba_feasible,
                    max_growth_rate,
                    reconstruction_params,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NOW())
                """,
                [
                    model_id,
                    genome_id,
                    tool,
                    str(file_path),
                    num_reactions,
                    num_metabolites,
                    num_genes,
                    fba_feasible,
                    max_growth_rate,
                    json.dumps(reconstruction_params) if reconstruction_params else None,
                ],
            )

        # Also save to JSON cache for quick access
        cache_file = self.cache_dir / f"{model_id}.json"
        metadata = {
            "model_id": model_id,
            "genome_id": genome_id,
            "reconstruction_tool": tool,
            "file_path": str(file_path),
            "num_reactions": num_reactions,
            "num_metabolites": num_metabolites,
            "num_genes": num_genes,
            "fba_feasible": fba_feasible,
            "max_growth_rate": max_growth_rate,
            "reconstruction_params": reconstruction_params,
            "created_at": datetime.now().isoformat(),
        }

        with open(cache_file, "w") as f:
            json.dump(metadata, f, indent=2)

        return model_id

    def get_model_metadata(
        self, genome_id: str, tool: str, version: int = 1
    ) -> Optional[Dict[str, Any]]:
        """
        Get model metadata from database or cache.

        Args:
            genome_id: Genome ID
            tool: Reconstruction tool
            version: Model version number

        Returns:
            Model metadata dictionary or None if not found

        Example:
            >>> cache = ModelCache()  # doctest: +SKIP
            >>> metadata = cache.get_model_metadata("SAMN31331780", "carveme")  # doctest: +SKIP
        """
        model_id = f"{genome_id}_{tool}_v{version}"
        return self.get_model_metadata_by_id(model_id)

    def get_model_metadata_by_id(
        self, model_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get model metadata by its fully-qualified model ID.

        The model ID is the ``{genome_id}_{tool}_v{version}`` string produced by
        :meth:`get_model_path` / :meth:`save_model_metadata`. Use this when you
        already hold a model ID and don't want to re-derive it from parts.

        Args:
            model_id: Fully-qualified model ID (e.g. ``SAMN31331780_carveme_v1``)

        Returns:
            Model metadata dictionary or None if not found

        Example:
            >>> cache = ModelCache()  # doctest: +SKIP
            >>> metadata = cache.get_model_metadata_by_id(  # doctest: +SKIP
            ...     "SAMN31331780_carveme_v1"
            ... )
        """
        # Try JSON cache first (faster)
        cache_file = self.cache_dir / f"{model_id}.json"
        if cache_file.exists():
            with open(cache_file) as f:
                return json.load(f)

        # Fall back to database
        with duckdb.connect(str(self.db_path)) as conn:
            result = conn.execute(
                """
                SELECT
                    model_id,
                    genome_id,
                    reconstruction_tool,
                    file_path,
                    num_reactions,
                    num_metabolites,
                    num_genes,
                    fba_feasible,
                    max_growth_rate,
                    reconstruction_params,
                    created_at
                FROM gem_models
                WHERE model_id = ?
                """,
                [model_id],
            ).fetchone()

        if not result:
            return None

        return {
            "model_id": result[0],
            "genome_id": result[1],
            "reconstruction_tool": result[2],
            "file_path": result[3],
            "num_reactions": result[4],
            "num_metabolites": result[5],
            "num_genes": result[6],
            "fba_feasible": result[7],
            "max_growth_rate": result[8],
            "reconstruction_params": json.loads(result[9]) if result[9] else None,
            "created_at": result[10],
        }

    def list_models(
        self, genome_id: Optional[str] = None, tool: Optional[str] = None
    ) -> list[Dict[str, Any]]:
        """
        List all cached models, optionally filtered.

        Args:
            genome_id: Filter by genome ID (optional)
            tool: Filter by reconstruction tool (optional)

        Returns:
            List of model metadata dictionaries

        Example:
            >>> cache = ModelCache()  # doctest: +SKIP
            >>> models = cache.list_models(tool="carveme")  # doctest: +SKIP
            >>> print(len(models))  # doctest: +SKIP
            15
        """
        where_clauses = []
        params = []

        if genome_id:
            where_clauses.append("genome_id = ?")
            params.append(genome_id)
        if tool:
            where_clauses.append("reconstruction_tool = ?")
            params.append(tool)

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        with duckdb.connect(str(self.db_path)) as conn:
            result = conn.execute(
                f"""
                SELECT
                    model_id,
                    genome_id,
                    reconstruction_tool,
                    file_path,
                    num_reactions,
                    num_metabolites,
                    num_genes,
                    fba_feasible,
                    max_growth_rate,
                    created_at
                FROM gem_models
                WHERE {where_sql}
                ORDER BY created_at DESC
                """,
                params,
            ).fetchall()

        return [
            {
                "model_id": row[0],
                "genome_id": row[1],
                "reconstruction_tool": row[2],
                "file_path": row[3],
                "num_reactions": row[4],
                "num_metabolites": row[5],
                "num_genes": row[6],
                "fba_feasible": row[7],
                "max_growth_rate": row[8],
                "created_at": row[9],
            }
            for row in result
        ]

    def clear_cache(
        self, genome_id: Optional[str] = None, tool: Optional[str] = None
    ) -> int:
        """
        Clear cached models.

        Args:
            genome_id: Clear only this genome (optional)
            tool: Clear only this tool (optional)

        Returns:
            Number of models cleared

        Example:
            >>> cache = ModelCache()  # doctest: +SKIP
            >>> count = cache.clear_cache(tool="carveme")  # doctest: +SKIP
        """
        models = self.list_models(genome_id, tool)
        count = 0

        for model in models:
            # Delete model file
            model_path = Path(model["file_path"])
            if model_path.exists():
                model_path.unlink()
                count += 1

            # Delete JSON cache
            cache_file = self.cache_dir / f"{model['model_id']}.json"
            if cache_file.exists():
                cache_file.unlink()

            # Delete from database
            with duckdb.connect(str(self.db_path)) as conn:
                conn.execute(
                    "DELETE FROM gem_models WHERE model_id = ?",
                    [model["model_id"]],
                )

        return count
