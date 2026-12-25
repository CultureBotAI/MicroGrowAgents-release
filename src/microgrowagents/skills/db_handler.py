"""
Database handler for skills framework.

Provides database validation, auto-initialization, and connection pooling.
"""

import os
from typing import Optional
import duckdb

from microgrowagents.failures import report_degraded_operation


class DatabaseHandler:
    """
    Handle database validation and initialization for skills.

    Provides:
    - Database validation (check required tables exist)
    - Auto-initialization from data/raw/ if missing
    - Connection pooling

    Examples:
        >>> handler = DatabaseHandler()
        >>> if handler.validate():
        ...     conn = handler.get_connection()
    """

    # Required tables for skills to function
    REQUIRED_TABLES = [
        "media",
        "ingredients",
        "media_ingredients",
        "organisms",
        "chemical_properties",
        "kg_nodes",
        "kg_edges",
    ]

    def __init__(self, db_path: Optional[str] = None):
        """
        Initialize database handler.

        Args:
            db_path: Path to DuckDB database file. If None, uses default.
        """
        if db_path is None:
            # Default to data/processed/microgrow.duckdb
            db_path = "data/processed/microgrow.duckdb"

        self.db_path = db_path
        self._connection: "duckdb.DuckDBPyConnection | None" = None

    def validate(self) -> bool:
        """
        Validate database exists and has required tables.

        Returns:
            True if database valid, False otherwise

        Examples:
            >>> handler = DatabaseHandler()
            >>> handler.validate()
            True
        """
        # Check if database file exists
        if not os.path.exists(self.db_path):
            # Try to auto-initialize
            return self._initialize_database()

        # Check if required tables exist
        try:
            conn = self.get_connection()
            tables = conn.execute(
                "SELECT table_name FROM information_schema.tables"
            ).fetchall()
            table_names = {table[0] for table in tables}

            missing_tables = [
                table for table in self.REQUIRED_TABLES
                if table not in table_names
            ]

            if missing_tables:
                # Try to auto-initialize
                return self._initialize_database()

            return True

        except Exception as error:
            report_degraded_operation(
                "skills.database.validate", error, db_path=self.db_path
            )
            return False

    def get_connection(self) -> duckdb.DuckDBPyConnection:
        """
        Get database connection (creates if needed).

        Returns:
            DuckDB connection

        Examples:
            >>> handler = DatabaseHandler()
            >>> conn = handler.get_connection()
            >>> result = conn.execute("SELECT COUNT(*) FROM kg_nodes").fetchone()
        """
        if self._connection is None:
            self._connection = duckdb.connect(self.db_path)

        return self._connection

    def _initialize_database(self) -> bool:
        """Refuse to build the database from the skills layer (#443 inst. 5).

        This method used to be a second, independent KG writer: a positional
        ``COPY kg_edges FROM data/raw/…`` (the real exports live under
        ``data/raw/kg_microbe_core/``), unchunked, inside a try/except that
        swallowed failures to False and could leave a half-written DB behind
        (schema + nodes, no edges). Every table the analyses query must come
        from the ONE documented build path, whose loaders validate columns,
        chunk the reads, and fail loudly.

        Returns False always, after printing that path.
        """
        print(
            f"Database missing or incomplete at {self.db_path}: skills do not "
            "build databases. `just download` installs a prebuilt database; "
            "check its required tables with `just verify-db`. Before downloading or rebuilding, "
            "move any existing microgrow.duckdb and microgrow.duckdb.wal together "
            "aside to a backup outside data/raw/ and data/processed/, and keep it. "
            "To rebuild from raw inputs, run `just build-db` "
            "(chains DataLoader, KGLoader and the genome loader)."
        )
        return False

    def close(self):
        """
        Close database connection.

        Examples:
            >>> handler = DatabaseHandler()
            >>> conn = handler.get_connection()
            >>> handler.close()
        """
        if self._connection:
            self._connection.close()
            self._connection = None
