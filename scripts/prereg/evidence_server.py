"""Read-only MCP tools over a closed evidence inventory (#728, #729).

No model-generated SQL, shell command, filename outside the manifest, or URL is
executed. This measures access to a fixed corpus, not new network retrieval.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from microgrowagents.analysis.agentic_evidence import verify_bundle


def _schema(properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": required or [],
        "additionalProperties": False,
    }


TEXT = {"type": "string"}
PAGE = {
    "offset": {"type": "integer", "minimum": 0},
    "limit": {"type": "integer", "minimum": 1, "maximum": 50},
}
TOOLS = [
    ("list_evidence", "List the complete frozen evidence inventory and table names.", _schema({})),
    (
        "read_evidence",
        "Read a registered evidence file, paginated in characters (max 30000).",
        _schema({"file": TEXT, "offset": {"type": "integer", "minimum": 0}}, ["file"]),
    ),
    (
        "query_database",
        "Filter a frozen CSV/TSV table by a literal substring across fields. This is not a SQL interpreter.",
        _schema({"table": TEXT, "term": TEXT, **PAGE}, ["table"]),
    ),
    (
        "analyze_genome",
        "Find AM1 Bakta product annotations by literal substring, with CDS multiplicities.",
        _schema({"term": TEXT, **PAGE}, ["term"]),
    ),
    (
        "query_knowledge_graph",
        "Find entries across frozen CMM knowledge tables by literal substring; returns source paths.",
        _schema({"term": TEXT, **PAGE}, ["term"]),
    ),
    (
        "find_alternates",
        "Query frozen MGA cosine embedding neighbors by ingredient name or CHEBI identifier; no new index access.",
        _schema({"term": TEXT, **PAGE}, ["term"]),
    ),
    (
        "search_literature",
        "Search the frozen literature table. Full-text or live literature retrieval is outside this corpus.",
        _schema({"term": TEXT, **PAGE}, ["term"]),
    ),
    (
        "analyze_gaps",
        "Call the GapMind compatibility boundary; the available implementation has no computed pathway results.",
        _schema({"organism": TEXT}),
    ),
    (
        "check_evidence_integrity",
        "Compare every evidence file with the delivered checksum manifest.",
        _schema({}),
    ),
]
HISTORICAL_TOOLS = [
    (
        "interpret_experimental_results",
        "Execute the existing MGA interpretation skill on a registered analysis directory; output is returned from a new isolated directory.",
        _schema({"analysis_dir": TEXT, "clustering_dir": TEXT}, ["analysis_dir"]),
    ),
]


class EvidenceTools:
    """Serve only registered immutable files under a shared tool-call budget."""

    def __init__(
        self,
        bundle: Path,
        *,
        max_calls: int = 24,
        allow_drift: bool = False,
        historical: bool = False,
        generated_dir: Path | None = None,
        budget_path: Path | None = None,
    ):
        self.bundle = bundle.resolve()
        manifest = json.loads((self.bundle / "MANIFEST.json").read_text())
        self.files = {row["path"]: row for row in manifest["files"]}
        problems = verify_bundle(self.bundle)
        if problems and not allow_drift:
            raise ValueError("invalid evidence: " + "; ".join(problems))
        self.max_calls = max_calls
        self.calls = 0
        self.budget_path = budget_path
        self.historical = historical
        self.generated_dir = generated_dir
        self.embedding_index: Any = None

    @property
    def definitions(self) -> list[tuple[str, str, dict[str, Any]]]:
        """Only historical re-executions expose the original interpretation skill."""
        return TOOLS + (HISTORICAL_TOOLS if self.historical else [])

    def _path(self, name: str) -> Path:
        if name not in self.files:
            raise ValueError("file is not registered in the evidence inventory")
        path = self.bundle / name
        if path.is_symlink() or not path.resolve().is_relative_to(self.bundle):
            raise ValueError("registered file resolves outside the evidence directory")
        return path

    def _rows(self, name: str, term: str) -> Iterator[dict[str, str]]:
        path = self._path(name)
        if path.suffix not in {".csv", ".tsv"}:
            raise ValueError("query requires a CSV or TSV table")
        with path.open(newline="") as stream:
            for row in csv.DictReader(stream, delimiter="\t" if path.suffix == ".tsv" else ","):
                if term.casefold() in " ".join(str(v) for v in row.values()).casefold():
                    yield row

    def _directory(self, name: str) -> Path:
        path = (self.bundle / name).resolve()
        parents = {(self.bundle / member).parent.resolve() for member in self.files}
        if not path.is_relative_to(self.bundle) or path not in parents:
            raise ValueError("directory is not a registered input parent")
        return path

    def _claim_call(self) -> None:
        """Atomically share the session budget across any delegated MCP processes."""
        if self.budget_path is not None:
            import fcntl

            self.budget_path.parent.mkdir(parents=True, exist_ok=True)
            with self.budget_path.open("a+") as stream:
                fcntl.flock(stream, fcntl.LOCK_EX)
                stream.seek(0)
                count = int(stream.read() or "0")
                if count >= self.max_calls:
                    raise ValueError("shared evidence tool-call budget exhausted")
                self.calls = count + 1
                stream.seek(0)
                stream.truncate()
                stream.write(str(self.calls))
                stream.flush()
            return
        if self.calls >= self.max_calls:
            raise ValueError("shared evidence tool-call budget exhausted")
        self.calls += 1

    def call(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        """Execute a bounded query or return an explicit unavailable result."""
        self._claim_call()
        specs = {tool_name: schema for tool_name, _, schema in self.definitions}
        if name not in specs:
            raise ValueError("unknown tool")
        schema = specs[name]
        if set(args) - schema["properties"].keys() or any(
            key not in args for key in schema["required"]
        ):
            raise ValueError("invalid tool arguments")
        for key, value in args.items():
            expected = schema["properties"][key]["type"]
            if expected == "string" and not isinstance(value, str):
                raise ValueError(f"{key} must be a string")
        offset, limit = args.get("offset", 0), args.get("limit", 10)
        if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError("offset/limit outside permitted range")
        term = args.get("term", "")
        if len(term) > 256:
            raise ValueError("query term too long")
        if name == "list_evidence":
            return {
                "files": list(self.files.values()),
                "calls_remaining": self.max_calls - self.calls,
            }
        if name == "check_evidence_integrity":
            problems = verify_bundle(self.bundle)
            return {"status": "FAILED" if problems else "VERIFIED", "problems": problems}
        if name == "read_evidence":
            path = self._path(args["file"])
            if path.stat().st_size > 5_000_000:
                raise ValueError(
                    "large evidence must be queried through the table or embedding tools"
                )
            content = path.read_text()
            return {
                "source": args["file"],
                "text": content[offset : offset + 30000],
                "total_characters": len(content),
                "offset": offset,
            }
        if name == "interpret_experimental_results":
            from microgrowagents.skills.analysis.experimental.interpret_experimental_results import (
                InterpretExperimentalResultsSkill,
            )

            analysis = self._directory(args["analysis_dir"])
            clustering = (
                self._directory(args["clustering_dir"]) if args.get("clustering_dir") else None
            )
            if self.generated_dir is None:
                raise ValueError("no isolated output directory configured")
            output = self.generated_dir / f"interpretation-{self.calls}"
            output.mkdir(parents=True, exist_ok=False)
            result = InterpretExperimentalResultsSkill().execute(
                analysis_dir=analysis, clustering_dir=clustering, output_dir=output
            )
            return {
                "source": "InterpretExperimentalResultsSkill",
                "artifacts": {path.name: path.read_text() for path in sorted(output.glob("*.md"))},
                "result": result,
            }
        if name == "analyze_gaps":
            return {
                "success": False,
                "status": "UNAVAILABLE",
                "pathways": [],
                "reason": "GapMind has no computed pathway results in the frozen evaluation corpus.",
                "source": "GapMind compatibility boundary (#57)",
            }
        table = {
            "analyze_genome": "genome_products.tsv",
            "find_alternates": "embedding_neighbors.tsv",
            "search_literature": "literature.tsv",
        }.get(name, args.get("table"))
        if (
            name == "find_alternates"
            and self.historical
            and "embedding_neighbors.tsv" not in self.files
        ):
            from microgrowagents.utils.embedding_index import EmbeddingIndex

            indexes = [path for path in self.files if path.endswith(".npz")]
            if len(indexes) != 1:
                raise ValueError("exactly one registered embedding index is required")
            if self.embedding_index is None:
                self.embedding_index = EmbeddingIndex(
                    embedding_path=self._path(indexes[0]), use_faiss=False
                )
                self.embedding_index.load_filtered_embeddings()
            pairs = self.embedding_index.find_similar(term, top_k=min(6, len(self.embedding_index)))
            return {
                "source": indexes[0],
                "rows": [
                    {"neighbor_id": node, "cosine_similarity": score}
                    for node, score in pairs
                    if node != term
                ],
            }
        rows: Iterator[dict[str, Any]]
        if name == "query_knowledge_graph":
            rows = (
                {"source": path, **row}
                for path in sorted(self.files)
                if path.startswith("sheets/")
                or (self.historical and path.endswith("merged-kg_nodes.tsv"))
                for row in self._rows(path, term)
            )
            source = "frozen CMM knowledge tables"
        else:
            if table is None:
                raise ValueError("a table is required")
            rows = self._rows(table, term)
            source = table
        page: list[dict[str, Any]] = []
        count, size = 0, 0
        for count, row in enumerate(rows, 1):
            if count > offset and len(page) < limit:
                length = len(json.dumps(row))
                if not page or size + length <= 30000:
                    page.append(row)
                    size += length
                else:
                    # Do not resume collecting later smaller rows: pagination
                    # must remain contiguous even when the byte budget is hit.
                    limit = len(page)
        return {
            "source": source,
            "rows": page,
            "total_matches": count,
            "offset": offset,
            "next_offset": offset + len(page) if offset + len(page) < count else None,
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--max-calls", type=int, default=24)
    parser.add_argument("--allow-drift-fixture", action="store_true")
    parser.add_argument("--historical", action="store_true")
    args = parser.parse_args()
    tools = EvidenceTools(
        args.bundle,
        max_calls=args.max_calls,
        allow_drift=args.allow_drift_fixture,
        historical=args.historical,
        generated_dir=args.log.parent / "generated",
        budget_path=args.log.parent / "evidence_call_budget.txt",
    )
    for line in sys.stdin:
        request = json.loads(line)
        if "id" not in request:
            continue
        method = request.get("method")
        if method == "initialize":
            result = {
                "protocolVersion": request.get("params", {}).get("protocolVersion", "2024-11-05"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "mga-frozen-evidence", "version": "1.0.0"},
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {
                "tools": [
                    {"name": name, "description": description, "inputSchema": schema}
                    for name, description, schema in tools.definitions
                ]
            }
        elif method == "tools/call":
            params = request.get("params", {})
            failed = False
            try:
                with redirect_stdout(sys.stderr):
                    value = tools.call(params.get("name"), params.get("arguments", {}))
            except (ValueError, OSError, KeyError) as exc:
                value, failed = {"status": "ERROR", "reason": str(exc)}, True
            result = {
                "content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False)}],
                "isError": failed,
            }
            args.log.parent.mkdir(parents=True, exist_ok=True)
            with args.log.open("a") as stream:
                stream.write(
                    json.dumps(
                        {
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                            "rpc_id": request["id"],
                            "tool": params.get("name"),
                            "failed": failed,
                            "source": value.get("source"),
                            "input_sha256": hashlib.sha256(
                                json.dumps(
                                    params.get("arguments", {}), sort_keys=True, ensure_ascii=False
                                ).encode()
                            ).hexdigest(),
                            "output_sha256": hashlib.sha256(
                                json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
                            ).hexdigest(),
                        }
                    )
                    + "\n"
                )
        else:
            print(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": request["id"],
                        "error": {"code": -32601, "message": "Method not found"},
                    }
                ),
                flush=True,
            )
            continue
        print(json.dumps({"jsonrpc": "2.0", "id": request["id"], "result": result}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
